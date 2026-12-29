"""Answers like the OpenAI API, with the canned results of the demo model."""

import asyncio
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

from app.llm.demo import DemoModel

PURPOSES = {
    "Profile": "parse_cv",
    "WrittenQuestions": "write_questions",
    "Assessment": "assess_answer",
}


class AnyResult:
    @staticmethod
    def model_validate(value: Any) -> Any:
        return value


class Handler(BaseHTTPRequestHandler):
    def do_POST(self) -> None:
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        purpose = PURPOSES[body["response_format"]["json_schema"]["name"]]
        data = json.loads(body["messages"][1]["content"])
        result = asyncio.run(DemoModel().generate(purpose, "", data, AnyResult))  # type: ignore
        answer = {
            "id": "1",
            "object": "chat.completion",
            "created": 0,
            "model": body["model"],
            "choices": [
                {
                    "index": 0,
                    "finish_reason": "stop",
                    "message": {"role": "assistant", "content": json.dumps(result)},
                }
            ],
            "usage": {"prompt_tokens": 100, "completion_tokens": 50, "total_tokens": 150},
        }
        content = json.dumps(answer).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        self.wfile.write(content)


ThreadingHTTPServer(("", 8080), Handler).serve_forever()
