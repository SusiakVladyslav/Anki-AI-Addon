import pytest
from unittest.mock import MagicMock

import json
import requests

from ankiaddon.ai import openai_requests
from ankiaddon.ai.openai_requests import (
send_open_ai_request,
MissingAPIKeyError,
ServerUnavailableError,
InvalidResponseFormatError,
AIAddonException,
)
from ankiaddon.ai import request_exceptions


def test_extract_text_and_usage():
    mock_payload = {
        "choices": [
            {
                "message": {
                    "content": json.dumps({"generated_notes": [{"Front": "Question", "Back": "Answer"}]})
                }
            },

        ],
        "usage": {
            "prompt_tokens": 10,
            "completion_tokens": 50,
            "prompt_tokens_details": {
                "cached_tokens": 30
            }
        }
    }

    ai_output = openai_requests.extract_text_and_usage(mock_payload)

    assert ai_output.output_text == json.dumps({"generated_notes": [{"Front": "Question", "Back": "Answer"}]})
    assert ai_output.input_tokens == 10
    assert ai_output.output_tokens == 50
    assert ai_output.cache_input_tokens == 30

def test_extract_text_and_usage_empty_dict():
    output = openai_requests.extract_text_and_usage({})

    assert output.output_text is None
    assert output.input_tokens == 0
    assert output.output_tokens == 0
    assert output.cache_input_tokens == 0

def test_extract_text_and_usage_invalid_json_content():
    mock_payload = {"choices": [{"message": {"content": "not valid json"}}]}

    with pytest.raises(request_exceptions.InvalidResponseFormatError):
        openai_requests.extract_text_and_usage(mock_payload)

def _make_mock_response(status_code=200, json_data=None, json_error=False):
    mock_resp = MagicMock()
    mock_resp.status_code = status_code
    if json_error:
        mock_resp.json.side_effect = json.JSONDecodeError("Expecting value", "", 0)
    else:
        mock_resp.json.return_value = json_data or {}
    return mock_resp

def test_send_request_missing_api_key(monkeypatch):
    monkeypatch.setattr(openai_requests, "OPENAI_API_KEY", "   ")

    with pytest.raises(MissingAPIKeyError):
        send_open_ai_request("gpt-4o", "prompt", "[]", ["Front"], False)

def test_send_request_success_and_payload(monkeypatch):
    monkeypatch.setattr(openai_requests, "OPENAI_API_KEY", "sk-test-key")
    monkeypatch.setattr(openai_requests, "AI_URL", "https://api.example.com/v1/chat")

    fake_api_response = {
        "choices": [
            {"message": {"content": json.dumps({"generated_notes": [{"Front": "Hi", "Back": "Bye"}]})}}
        ],
        "usage": {"prompt_tokens": 50, "completion_tokens": 20},
    }

    mock_post = MagicMock(return_value=_make_mock_response(200, fake_api_response))
    monkeypatch.setattr(requests, "post", mock_post)

    result = send_open_ai_request(
        model="gpt-4o-mini",
        prompt="  Make it concise  ",
        input_data='[{"Front": "Hi", "Back": ""}]',
        selected_fields=["Front", "Back"],
        ai_decides_card_count=False,
    )

    assert result.output_json == {"generated_notes": [{"Front": "Hi", "Back": "Bye"}]}
    assert result.input_tokens == 50
    assert result.time_spent >= 0

    mock_post.assert_called_once()
    _, kwargs = mock_post.call_args
    assert kwargs["headers"]["Authorization"] == "Bearer sk-test-key"
    assert kwargs["timeout"] == 120

    sent_schema = kwargs["json"]["response_format"]["json_schema"]["schema"]
    item_schema = sent_schema["properties"]["generated_notes"]["items"]
    assert item_schema["required"] == ["Front", "Back"]
    assert "Front" in item_schema["properties"]
    assert "Back" in item_schema["properties"]

@pytest.mark.parametrize(
    "side_effect, expected_exception",
    [
        (requests.exceptions.Timeout(), ServerUnavailableError),
        (requests.exceptions.ConnectionError(), ServerUnavailableError),
        (requests.exceptions.RequestException("boom"), AIAddonException),
    ],
)
def test_send_request_network_errors(monkeypatch, side_effect, expected_exception):
    monkeypatch.setattr(openai_requests, "OPENAI_API_KEY", "sk-test-key")
    monkeypatch.setattr(requests, "post", MagicMock(side_effect=side_effect))

    with pytest.raises(expected_exception):
        send_open_ai_request("gpt-4o", "prompt", "[]", ["Front"], False)

def test_send_request_malformed_json_body(monkeypatch):
    monkeypatch.setattr(openai_requests, "OPENAI_API_KEY", "sk-test-key")
    monkeypatch.setattr(
        requests,
        "post",
        MagicMock(return_value=_make_mock_response(200, json_error=True)),
    )

    with pytest.raises(InvalidResponseFormatError):
        send_open_ai_request("gpt-4o", "prompt", "[]", ["Front"], False)