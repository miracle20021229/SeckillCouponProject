from pathlib import Path

from app.agent.schemas import Decision


class LLMProvider:
    def __init__(self, settings):
        self.settings = settings
        self.client = None
        self.prompt = (Path(__file__).parents[1] / "prompts/system.zh-CN.txt").read_text()

    def decide(self, message):
        from langchain_openai import ChatOpenAI

        if self.client is None:
            self.client = ChatOpenAI(
                model=self.settings.llm_model,
                api_key=self.settings.llm_api_key,
                base_url=self.settings.llm_base_url,
                timeout=self.settings.llm_timeout,
                max_retries=0,
                extra_body={"thinking": {"type": "disabled"}},
            ).with_structured_output(Decision, method="function_calling")
        return Decision.model_validate(
            self.client.invoke([("system", self.prompt), ("human", message)])
        )
