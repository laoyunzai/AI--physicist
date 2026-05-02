import asyncio
import os
import re
from pathlib import Path
from contextlib import contextmanager

from ai_scientist.universal_orchestrator import (
    UniversalRunAdapters,
    make_idea_adapter,
    make_novelty_adapter,
    make_plan_adapter,
    make_experiment_adapter,
    make_verification_adapter,
    make_plot_adapter,
    make_writeup_adapter,
    make_review_adapter,
    run_universal_pipeline,
)
from ai_scientist.web_runner import ObservableRunContext, run_observable_ai_scientist_pipeline
from web.backend.run_manager import RunManager
from web.backend.session_keys import SessionKeyStore
from web.backend.session_keys import ENV_BY_PROVIDER


@contextmanager
def _temporary_provider_key(provider: str, api_key: str | None):
    env_name = ENV_BY_PROVIDER.get(provider)
    previous = os.environ.get(env_name) if env_name else None
    if env_name and api_key:
        os.environ[env_name] = api_key
    try:
        yield
    finally:
        if env_name and api_key:
            if previous is None:
                os.environ.pop(env_name, None)
            else:
                os.environ[env_name] = previous


def _infer_stage_from_prompt(prompt: str) -> str | None:
    match = re.search(r"Current stage:\s*([a-z_-]+)", prompt, re.IGNORECASE)
    if match:
        return match.group(1)
    lower = prompt.lower()
    if "experiment.py" in lower:
        return "experiment"
    if "plot.py" in lower:
        return "plot"
    if "paper" in lower or "latex" in lower:
        return "writeup"
    if "review" in lower:
        return "review"
    return None


def _chunk_text(chunk, attr: str) -> str:
    try:
        delta = chunk.choices[0].delta
    except (AttributeError, IndexError, TypeError):
        return ""
    value = getattr(delta, attr, None)
    return value or ""


class ObservableLLMCall:
    def __init__(self, client, model_name: str, emit_event, fallback_call=None):
        self.client = client
        self.model_name = model_name
        self.emit_event = emit_event
        self.fallback_call = fallback_call

    def __call__(self, prompt: str, system_message: str) -> str:
        stage = _infer_stage_from_prompt(prompt)
        self.emit_event(
            "llm_started",
            f"Calling {self.model_name}",
            stage,
            {"model": self.model_name, "prompt_preview": prompt[:600]},
        )
        try:
            content = self._stream_chat(prompt, system_message, stage)
        except Exception as stream_error:
            if self.fallback_call is None:
                self.emit_event("stage_failed", str(stream_error), stage, {"error": str(stream_error)})
                raise
            try:
                content = self.fallback_call(prompt, system_message)
            except Exception as fallback_error:
                self.emit_event("stage_failed", str(fallback_error), stage, {"error": str(fallback_error)})
                raise
            self.emit_event(
                "llm_stream",
                "LLM output received",
                stage,
                {"delta": content, "content_preview": content[:2000], "fallback": True},
            )

        self.emit_event(
            "llm",
            "LLM response completed",
            stage,
            {"content_preview": content[:2000], "num_chars": len(content)},
        )
        return content

    def _stream_chat(self, prompt: str, system_message: str, stage: str | None) -> str:
        stream = self.client.chat.completions.create(
            model=self.model_name,
            messages=[
                {"role": "system", "content": system_message},
                {"role": "user", "content": prompt},
            ],
            temperature=0.75,
            max_tokens=4096,
            stream=True,
        )
        content_parts: list[str] = []
        for chunk in stream:
            reasoning = _chunk_text(chunk, "reasoning_content")
            if reasoning:
                self.emit_event("llm_reasoning", "Reasoning captured", stage, {"reasoning": reasoning})
            delta = _chunk_text(chunk, "content")
            if not delta:
                continue
            content_parts.append(delta)
            content = "".join(content_parts)
            self.emit_event(
                "llm_stream",
                "LLM output chunk",
                stage,
                {"delta": delta, "content_preview": content[-2000:]},
            )
        return "".join(content_parts)


def make_llm_call(
    provider: str,
    model_name: str,
    api_key: str | None,
    *,
    api_mode: str = "openai-compatible",
    base_url: str | None = None,
    emit_event=None,
):
    if api_mode == "openai-compatible" and base_url:
        from openai import OpenAI
        client = OpenAI(api_key=api_key, base_url=base_url, timeout=120)
        client_model = model_name

        def call(prompt: str, system_message: str) -> str:
            response = client.chat.completions.create(
                model=client_model,
                messages=[
                    {"role": "system", "content": system_message},
                    {"role": "user", "content": prompt},
                ],
                temperature=0.75,
                max_tokens=4096,
            )
            return response.choices[0].message.content or ""
    else:
        from ai_scientist.llm import create_client, get_response_from_llm

        with _temporary_provider_key(provider, api_key):
            client, client_model = create_client(model_name)

        def call(prompt: str, system_message: str) -> str:
            text, _ = get_response_from_llm(
                prompt,
                client=client,
                model=client_model,
                system_message=system_message,
                msg_history=[],
            )
            return text

    if emit_event:
        return ObservableLLMCall(client, client_model, emit_event, fallback_call=call)

    return call


async def run_observable_pipeline(manager: RunManager, run_id: str, session_keys: SessionKeyStore | None = None) -> None:
    run = manager.get_run(run_id)

    def emit(event_type, message, stage=None, payload=None):
        manager.emit(run_id, event_type, message, stage=stage, payload=payload or {})

    context = ObservableRunContext(
        run_id=run_id,
        topic=run.topic,
        workspace_dir=Path(run.artifact_dir) / "workspace",
        selected_skills=run.selected_skills,
        emit=emit,
        task_type=run.task_type,
        cancel_requested=lambda: manager.get_run(run_id).cancel_requested,
        pause_requested=lambda: manager.get_run(run_id).pause_requested,
        feedback_source=lambda stage: manager.consume_feedback(run_id, stage),
        set_status=lambda status, stage=None: manager.set_status(run_id, status, stage=stage),
    )
    try:
        if run.execution_mode == "local-smoke":
            await run_observable_ai_scientist_pipeline(context)
        else:
            api_key = session_keys.get_key(run.model_provider) if session_keys else None
            llm_call = make_llm_call(
                run.model_provider,
                run.model_name,
                api_key,
                api_mode=run.api_mode,
                base_url=run.base_url,
                emit_event=emit,
            )
            adapters = UniversalRunAdapters(
                idea=make_idea_adapter(llm_call),
                novelty=make_novelty_adapter(llm_call),
                plan=make_plan_adapter(llm_call),
                experiment=make_experiment_adapter(llm_call),
                verification=make_verification_adapter(),
                plot=make_plot_adapter(llm_call),
                writeup=make_writeup_adapter(llm_call),
                review=make_review_adapter(llm_call),
            )
            await run_universal_pipeline(context, adapters)
    except asyncio.CancelledError:
        manager.set_status(run_id, "canceled", stage=manager.get_run(run_id).current_stage)
        return
    except Exception as exc:
        manager.emit(run_id, "stage_failed", str(exc), stage=manager.get_run(run_id).current_stage, payload={"error": str(exc)})
        manager.set_status(run_id, "failed", stage=manager.get_run(run_id).current_stage)
        return
    if manager.get_run(run_id).cancel_requested:
        manager.set_status(run_id, "canceled", stage=manager.get_run(run_id).current_stage)
    else:
        manager.set_status(run_id, "completed", stage="review")
