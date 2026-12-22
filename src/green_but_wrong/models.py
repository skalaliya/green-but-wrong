"""Talk to any model provider through LiteLLM, and count what it costs."""

from .agent import Reply


class Model:
    def __init__(self, name: str, options: dict, price: tuple[float, float] | None = None):
        """`price` is US$ per million input and output tokens, for models LiteLLM can't price."""
        try:
            import litellm
        except ImportError:
            raise ValueError("this command needs `uv sync --extra agent`") from None
        self.litellm, self.name, self.options = litellm, name, options
        if price:
            known = {
                "input_cost_per_token": price[0] / 1e6,
                "output_cost_per_token": price[1] / 1e6,
            }
            litellm.register_model({name: {**known, "mode": "chat"}})
        try:
            free = (
                sum(litellm.cost_per_token(name, prompt_tokens=10**6, completion_tokens=10**6)) == 0
            )
        except Exception:
            free = True
        if free:
            # A cost limit means nothing if every request looks free.
            raise ValueError(f"no price is known for {name}; pass --price INPUT OUTPUT")

    def ask(self, messages: list[dict], **extra) -> Reply:
        settings = {"num_retries": 3, "timeout": 600, **self.options, **extra}
        response = self.litellm.completion(**{**settings, "model": self.name, "messages": messages})
        choice = response.choices[0]
        return Reply(
            message=choice.message.model_dump(exclude_none=True),
            text=choice.message.content or "",
            cost=self.litellm.completion_cost(response, model=self.name),
            input_tokens=response.usage.prompt_tokens,
            output_tokens=response.usage.completion_tokens,
            complete=choice.finish_reason != "length",
        )
