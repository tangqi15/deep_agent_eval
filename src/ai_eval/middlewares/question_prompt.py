from langchain.agents.middleware import dynamic_prompt
from langchain_core.messages import HumanMessage


def create_question_prompt_middleware(prompt):
    @dynamic_prompt
    def question_prompt(request):
        question = next(
            (
                message.text
                for message in reversed(request.messages)
                if isinstance(message, HumanMessage)
            ),
            "",
        )
        return prompt.compile(question=question)

    return question_prompt
