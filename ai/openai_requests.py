import requests
import time
import json
from typing import Any
from dataclasses import dataclass

from openai import RateLimitError

from .request_exceptions import *
from ..utils.constants import OPENAI_API_KEY, AI_URL

@dataclass()
class AiOutput:
    output_text: str | None = None
    output_json: dict[str, list[dict[str, str]]] | None = None
    input_tokens: int | None = None
    output_tokens: int | None = None
    cache_input_tokens: int | None = None
    time_spent: float | None = None


def send_open_ai_request(
    model: str,
    prompt: str,
    input_data: str,
    selected_fields: list[str],
    send_card_template_to_ai: bool,
    send_css_card_template_to_ai: bool,
    template: dict[str, Any],
    ai_decides_card_count: bool,
) -> AiOutput:

    if not OPENAI_API_KEY or not OPENAI_API_KEY.strip():
        raise MissingAPIKeyError(
            'OpenAI API key is missing. Please set it in Main-menu -> Tools.'
        )

    start_time = time.time()
    headers = {
        "Authorization": f"Bearer {OPENAI_API_KEY.strip()}",
        "Content-Type": "application/json",
    }

    system_instructions = (
        "ROLE:\n"
        "- You are an expert in creating effective Anki flashcards for active recall and long-term memory retention. "
        "- Create clear, accurate, concise, and useful learning materials from the provided information.\n\n"

        "INPUT:\n"
        "- You will receive a JSON array of Anki notes enclosed in <input_notes> tags. "
        "- Each object represents a note, with field names as keys and their current content as values. "
        "- Field names and note structures may vary.\n\n"
        
        "FLASHCARD QUALITY:\n"
        "- Test one clearly defined concept per flashcard.\n"
        "- Make questions specific, unambiguous, and independently understandable.\n"
        "- Include enough context to make each question clear without relying on other notes.\n"
        "- Prefer active recall and understanding over simple recognition.\n"
        "- Keep questions and answers concise without losing important information.\n"
        "- Avoid duplicate cards and unnecessary repetition.\n"
        "- Preserve factual accuracy and do not invent unsupported information.\n\n"

        "FIELD STRUCTURE:\n"
        "- Infer each field's purpose from its name, content, and context.\n"
        "- Assign questions, answers, explanations, and supplementary information to the appropriate fields.\n"
        "- Follow common conventions (e.g. Front/Question, Back/Answer, Extra/Explanation), "
        "but adapt to custom field names and structures.\n"
        "- Maintain logical relationships between fields and avoid unnecessary repetition.\n"
        "- Preserve every field key. If a field has no relevant content, return an empty string.\n\n"

        "HTML AND PRESENTATION:\n"
        "- Field content is rendered as HTML according to the Anki card template.\n"
        "- Use HTML to improve readability, structure, and visual hierarchy.\n"
        "- Use <br> for line breaks and <br><br> for paragraph spacing.\n"
        "- Use <b>, <i>, and <u> for appropriate emphasis.\n"
        "- Use <ul>/<li> for lists and <span style=\"color: ...\"> for occasional highlighting.\n"
        "- Group related information and visually separate distinct sections.\n"
        "- Keep formatting clean and minimal. Ensure all tags are properly closed.\n"
        "- Do not use <html>, <body>, scripts, external resources, or embedded images unless requested.\n"
        "- Return raw HTML inside JSON strings, without Markdown code blocks.\n\n"

        "OUTPUT:\n"
        "- Return only a JSON object with a \"generated_notes\" array.\n"
        "- Each note must contain exactly the field keys defined in the schema, "
        "and every field value must be a string.\n"
        "- Do not include additional properties or text outside the JSON object.\n\n"

        "USER INSTRUCTIONS:\n"
        "- The user's instructions are enclosed in <user_prompt> tags. "
        "- Follow their requested topic, language, style, and learning preferences "
        "unless they conflict with the required input or output structure.\n\n"
    )

    if send_card_template_to_ai or send_css_card_template_to_ai:
        system_instructions += (
            "TEMPLATE:\n"
            "- You will receive card template information in <card_template> tags.\n"
        )
        if send_card_template_to_ai:
            system_instructions += (
                "- Use the front and back template fields to understand which fields appear on each side "
                "and how they are displayed.\n"
                "- Organize generated content according to this layout.\n"
                "- Do not modify the template; only generate field content.\n"
        )
        if send_css_card_template_to_ai:
            system_instructions += (
                "- Reuse existing CSS classes from the template's \"css\" field when appropriate, "
                "and avoid inline colors that conflict with dark mode.\n"
            )

        system_instructions += "\n"


    if ai_decides_card_count:
        system_instructions += (
            "CARD COUNT:\n"
            "- Determine the appropriate number of notes based on the information and its complexity.\n"
            "- Split complex information into independently answerable notes when appropriate.\n"
            "- Cover all important concepts without unnecessary duplication or excessive detail.\n"
            "- The output count may differ from the input count.\n"
        )
    else:
        system_instructions += (
            "CARD COUNT:\n"
            "- Generate exactly one output note for each input note.\n"
            "- Do not add, remove, split, or merge notes.\n"
            "- Improve the existing notes without changing their number.\n"
        )

    field_properties = {
        field: {
            "type": "string",
            "description": f"Generated content for the '{field}' Anki field. Clean HTML tags allowed.",
        }
        for field in selected_fields
    }

    template_block = (
        f"\n<card_template>\n{json.dumps(template, ensure_ascii=False)}\n</card_template>\n"
        if send_card_template_to_ai or send_css_card_template_to_ai
        else ""
    )

    formatted_input = (
        f"\n<user_prompt>\n{prompt.strip()}\n</user_prompt>\n"
        f"{template_block}"
        f"\n<input_notes>\n{input_data.strip()}\n</input_notes>\n\n"
    )

    data = {
        "model": model,
        "store": True,
        "messages": [
            {"role": "system", "content": system_instructions},
            {"role": "user", "content": formatted_input},
        ],
        "response_format": {
            "type": "json_schema",
            "json_schema": {
                "name": "anki_cards_response",
                "strict": True,
                "schema": {
                    "type": "object",
                    "properties": {
                        "generated_notes": {
                            "type": "array",
                            "items": {
                                "type": "object",
                                "properties": field_properties,
                                "required": selected_fields,
                                "additionalProperties": False,
                            },
                        }
                    },
                    "required": ["generated_notes"],
                    "additionalProperties": False,
                },
            },
        },
    }

    timeout=120

    try:
        response = requests.post(AI_URL, headers=headers, json=data, timeout=timeout)
    except requests.exceptions.Timeout:
        raise ServerUnavailableError(
            f"The request to OpenAI timed out ({timeout}s). Check your internet connection or lower the note count.")
    except requests.exceptions.ConnectionError:
        raise ServerUnavailableError(
            "Could not connect to OpenAI services. Check your internet connection or proxy settings.")
    except requests.exceptions.RequestException as err:
        raise AIAddonException(f"Network error occurred: {err}")

    handle_http_error(response=response)

    try:
        result = response.json()
    except json.JSONDecodeError:
        raise InvalidResponseFormatError(f"Received malformed response body (HTTP {response.status_code}). "
                                         f"Please try generating notes again")

    ai_output = extract_text_and_usage(result)
    ai_output.time_spent = time.time() - start_time

    return ai_output


def extract_text_and_usage(result: dict[str, Any]) -> AiOutput:
    ai_output = AiOutput()

    choices = result.get("choices", [])
    if choices:
        message = choices[0].get("message", {})
        ai_output.output_text = message.get("content")

        if ai_output.output_text:
            try:
                ai_output.output_json = json.loads(ai_output.output_text)
            except json.JSONDecodeError:
                raise InvalidResponseFormatError(
                    "The AI returned invalid JSON inside the message content. "
                    "Please try generating notes again."
                )


    usage = result.get("usage", {})
    ai_output.input_tokens = usage.get("prompt_tokens", 0)
    ai_output.output_tokens = usage.get("completion_tokens", 0)
    ai_output.cache_input_tokens = usage.get("prompt_tokens_details", {}).get(
        "cached_tokens", 0
    )

    return ai_output


def handle_http_error(response: requests.Response) -> None:
    try:
        body = response.json()
    except (json.JSONDecodeError, ValueError):
        body = {}

    error = body.get("error", {}) if isinstance(body, dict) else {}

    if isinstance(error, dict):
        error_code = error.get("code", "")
        error_message = error.get("message", "")
    else:
        error_code = ""
        error_message = str(error)

    status = response.status_code

    if status == 400:
        raise InvalidServiceTier(
            f"Invalid service_tier for the project. Update the allowed service tiers in project settings."
        )

    if status == 401:
        raise InvalidAPIKeyError(
            f"Invalid API key provided. Please check your OpenAI API key in add-on settings."
            f"Error_message: {error_message}"
        )

    if status == 403:
        raise NotSupportedTerritoryError(
            "You are accessing the API from an unsupported country, region, or territory."
        )

    if status == 404:
        raise InvalidRequestError(
            "The requested model or API endpoint was not found."
        )

    if status == 429:
        if error_code in {
            "insufficient_quota",
            "credit_balance_exhausted",
            "organization_spend_limit_exceeded",
            "project_spend_limit_exceeded",
            "organization_usage_limit_exceeded",
        }:
            raise QuotaError(
                "OpenAI usage quota or billing limit exceeded. "
                "Check your API account limits."
            )

        raise RateLimitError(
            "OpenAI rate limit exceeded. Please wait before retrying."
        )

    if status >= 500:
        raise ServerUnavailableError(
            f"OpenAI server error (HTTP {status}). Try again later."
        )

    if not response.ok:
        raise AIAddonException(
            f"OpenAI API request failed (HTTP {status}): "
            f"{error_message or 'Unknown error'}"
        )


if __name__ == '__main__':
    pass
