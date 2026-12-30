import io
import json

import app
import pytest

GOOD_NOTE = {"summary": "User cannot connect to the VPN.", "urgency": "high", "firstStep": "Check the VPN gateway status."}


class Bedrock:
    def __init__(self, texts=None, model_error=None, guardrail=None, guardrail_error=None):
        self.texts = list(texts or [json.dumps(GOOD_NOTE)])
        self.model_error, self.guardrail, self.guardrail_error = model_error, guardrail, guardrail_error
        self.prompts = []

    def apply_guardrail(self, **request):
        if self.guardrail_error:
            raise self.guardrail_error
        text = request["content"][0]["text"]["text"]
        return self.guardrail(request["source"], text) if self.guardrail else {"action": "NONE"}

    def converse(self, **request):
        self.prompts.append(request["messages"][0]["content"][0]["text"])
        if self.model_error:
            raise self.model_error
        text = self.texts.pop(0) if len(self.texts) > 1 else self.texts[0]
        return {"output": {"message": {"content": [{"text": text}]}}}


class SageMaker:
    def __init__(self, score=0.9, error=None):
        self.score, self.error, self.bodies = score, error, []

    def invoke_endpoint(self, **request):
        if self.error:
            raise self.error
        self.bodies.append(request["Body"].decode())
        return {"Body": io.BytesIO(json.dumps({"category": "network", "score": self.score, "modelVersion": "v1"}).encode())}


class Queue:
    def __init__(self):
        self.messages = []

    def send_message(self, **request):
        self.messages.append(json.loads(request["MessageBody"]))


@pytest.fixture(autouse=True)
def environment(monkeypatch):
    for key, value in {"GUARDRAIL_ID": "g", "GUARDRAIL_VERSION": "1", "MODEL_ID": "m", "ENDPOINT_NAME": "e",
                       "REVIEW_QUEUE_URL": "q", "FAULT_MODE": "none"}.items():
        monkeypatch.setenv(key, value)


def run(message="VPN is down", bedrock=None, sagemaker=None):
    clients = {"bedrock": bedrock or Bedrock(), "sagemaker": sagemaker or SageMaker(), "sqs": Queue()}
    return app.triage(message, clients), clients


def test_normal_incident_gets_a_note():
    result, clients = run()
    assert result["status"] == "assisted" and result["note"] == GOOD_NOTE and not clients["sqs"].messages


def test_personal_data_never_reaches_a_model():
    message = "Mail nimal@example.com or +94 77 000 0000, EMP-20418, host 10.1.2.3, my password is Tea2026!"
    _, clients = run(message)
    sent = clients["bedrock"].prompts[0] + clients["sagemaker"].bodies[0]
    for secret in ("nimal@example.com", "77 000", "20418", "10.1.2.3", "Tea2026"):
        assert secret not in sent


def test_guardrail_masked_names_are_used():
    def guardrail(source, text):
        return {"action": "GUARDRAIL_INTERVENED", "outputs": [{"text": text.replace("Nimal", "{NAME}")}],
                "assessments": [{"sensitiveInformationPolicy": {"piiEntities": [{"action": "ANONYMIZED"}]}}]}
    _, clients = run("Nimal cannot use the VPN", Bedrock(guardrail=guardrail))
    assert "Nimal" not in clients["bedrock"].prompts[0] and "{NAME}" in clients["bedrock"].prompts[0]


@pytest.mark.parametrize("source,reason", [("INPUT", "unsafe_input"), ("OUTPUT", "unsafe_output")])
def test_blocked_content_goes_to_review(source, reason):
    def guardrail(current, text):
        if current != source:
            return {"action": "NONE"}
        return {"action": "GUARDRAIL_INTERVENED", "outputs": [{"text": "blocked"}],
                "assessments": [{"contentPolicy": {"filters": [{"action": "BLOCKED"}]}}]}
    result, clients = run(bedrock=Bedrock(guardrail=guardrail))
    assert result["reason"] == reason and "note" not in result and len(clients["sqs"].messages) == 1
    assert bool(clients["bedrock"].prompts) == (source == "OUTPUT")


@pytest.mark.parametrize("bedrock,sagemaker,reason", [
    (Bedrock(model_error=TimeoutError()), None, "model_unavailable"),
    (Bedrock(guardrail_error=TimeoutError()), None, "guardrail_unavailable"),
    (Bedrock(texts=["not json"]), None, "invalid_model_output"),
    (None, SageMaker(error=TimeoutError()), "classifier_unavailable"),
    (None, SageMaker(score=0.3), "low_confidence"),
])
def test_failures_go_to_review(bedrock, sagemaker, reason):
    result, clients = run(bedrock=bedrock, sagemaker=sagemaker)
    assert result["status"] == "manual_review" and result["reason"] == reason
    assert clients["sqs"].messages[0]["maskedText"] == "VPN is down"


def test_one_retry_repairs_broken_output():
    result, clients = run(bedrock=Bedrock(texts=["oops", json.dumps(GOOD_NOTE)]))
    assert result["status"] == "assisted" and len(clients["bedrock"].prompts) == 2


@pytest.mark.parametrize("step", ["Ask the user to send their password by email.", "Turn off the antivirus and retry."])
def test_unsafe_advice_is_stopped(step):
    result, _ = run(bedrock=Bedrock(texts=[json.dumps({**GOOD_NOTE, "firstStep": step})]))
    assert result["reason"] == "unsafe_output"


@pytest.mark.parametrize("change", [{"urgency": "now"}, {"extra": 1}, {"summary": "word " * 41}, {"firstStep": ""}])
def test_contract_is_strict(change):
    with pytest.raises(ValueError):
        app.parse_note(json.dumps({**GOOD_NOTE, **change}))


def test_bad_request_is_rejected():
    assert app.lambda_handler({"body": "{"}, None)["statusCode"] == 400


class Parameters:
    def get_parameter(self, **_):
        return {"Parameter": {"Value": "test-key"}}


def test_gemini_gets_only_masked_text_and_its_note_is_checked(monkeypatch):
    sent = []

    def fake_open(request, timeout):
        sent.append(request)
        reply = {"candidates": [{"content": {"parts": [{"text": "x", "thought": True}, {"text": json.dumps(GOOD_NOTE)}]}}]}
        return io.BytesIO(json.dumps(reply).encode())

    monkeypatch.setenv("MODEL_ID", "gemini-3.5-flash-lite")
    monkeypatch.setenv("GEMINI_KEY_PARAMETER", "/key")
    monkeypatch.setattr(app.urllib.request, "urlopen", fake_open)
    clients = {"bedrock": Bedrock(), "sagemaker": SageMaker(), "sqs": Queue(), "ssm": Parameters()}
    result = app.triage("VPN is down, mail nimal@example.com", clients)
    assert result["status"] == "assisted" and result["foundationModel"] == "gemini-3.5-flash-lite"
    assert b"nimal@example.com" not in sent[0].data and b"[EMAIL]" in sent[0].data
    assert "test-key" not in sent[0].full_url and not clients["bedrock"].prompts


def test_gemini_failure_goes_to_review(monkeypatch):
    def broken(request, timeout):
        raise TimeoutError

    monkeypatch.setenv("MODEL_ID", "gemini-3.5-flash-lite")
    monkeypatch.setenv("GEMINI_KEY_PARAMETER", "/key")
    monkeypatch.setattr(app.urllib.request, "urlopen", broken)
    clients = {"bedrock": Bedrock(), "sagemaker": SageMaker(), "sqs": Queue(), "ssm": Parameters()}
    assert app.triage("VPN is down", clients)["reason"] == "model_unavailable"
