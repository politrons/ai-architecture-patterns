"""Log token usage and the estimated cost without printing messages."""

from litellm.integrations.custom_logger import CustomLogger


class CostTracker(CustomLogger):
    async def async_log_success_event(self, kwargs, response_obj, start_time, end_time):
        """LiteLLM calls this hook after a successful translation and supplies its cost in USD."""
        usage = response_obj.usage
        print(
            f"Cost tracking | {kwargs['model']} | "
            f"Input: {usage.prompt_tokens} | Output: {usage.completion_tokens} | "
            f"Estimated USD: {kwargs['response_cost']:.6f}",
            flush=True,
        )


cost_tracker = CostTracker()
