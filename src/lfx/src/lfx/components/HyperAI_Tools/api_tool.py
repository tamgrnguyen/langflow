from typing import Any

import httpx
from pydantic import BaseModel, Field

from lfx.base.langchain_utilities.model import LCToolComponent
from lfx.field_typing import Tool
from lfx.io import DropdownInput, MessageTextInput, MultilineInput, SecretStrInput
from lfx.schema.data import Data


class APIToolComponent(LCToolComponent):
    display_name = "API Tool"
    description = "Make HTTP requests to external APIs with customizable headers and authentication."
    documentation: str = "https://docs.langflow.org/components-custom-components"
    icon = "Globe"
    name = "APITool"

    inputs = [
        MessageTextInput(
            name="url",
            display_name="API URL",
            info="The full URL of the API endpoint to call.",
            required=True,
            tool_mode=True,
        ),
        DropdownInput(
            name="method",
            display_name="HTTP Method",
            info="The HTTP method to use for the request.",
            options=["GET", "POST", "PUT", "PATCH", "DELETE"],
            value="GET",
        ),
        MultilineInput(
            name="body",
            display_name="Request Body (JSON)",
            info="Optional JSON body for POST/PUT/PATCH requests.",
            advanced=True,
        ),
        SecretStrInput(
            name="bearer_token",
            display_name="Bearer Token",
            info="Optional Bearer token for authentication.",
            advanced=True,
        ),
        MessageTextInput(
            name="additional_headers",
            display_name="Additional Headers (JSON)",
            info="Optional additional headers as JSON object.",
            advanced=True,
        ),
    ]

    class APIToolSchema(BaseModel):
        url: str = Field(..., description="The API endpoint URL to call.")
        method: str = Field(default="GET", description="HTTP method (GET, POST, PUT, PATCH, DELETE).")
        body: str | None = Field(None, description="Optional JSON body for the request.")

    def run_model(self) -> list[Data]:
        """Execute the API call and return the response."""
        result = self._make_api_call(
            url=self.url,
            method=self.method,
            body=self.body,
            bearer_token=self.bearer_token,
            additional_headers=self.additional_headers,
        )
        return [Data(data=result)]

    def build_tool(self) -> Tool:
        """Build a LangChain structured tool from this component."""
        try:
            from langchain.tools import StructuredTool
        except ImportError as e:
            msg = "langchain is not available"
            raise ImportError(msg) from e

        return StructuredTool.from_function(
            name="api_tool",
            description="Make HTTP requests to external APIs. Provide the URL, HTTP method, and optional body.",
            func=self._tool_wrapper,
            args_schema=self.APIToolSchema,
        )

    def _tool_wrapper(self, url: str, method: str = "GET", body: str | None = None) -> list[Data]:
        """Wrapper method for the tool."""
        result = self._make_api_call(
            url=url,
            method=method,
            body=body,
            bearer_token=self.bearer_token if hasattr(self, "bearer_token") else None,
            additional_headers=self.additional_headers if hasattr(self, "additional_headers") else None,
        )
        return [Data(data=result)]

    def _make_api_call(
        self,
        url: str,
        method: str = "GET",
        body: str | None = None,
        bearer_token: str | None = None,
        additional_headers: str | None = None,
    ) -> dict[str, Any]:
        """Make the actual HTTP API call."""
        import json

        # Prepare headers
        headers = {"Content-Type": "application/json"}

        # Add bearer token if provided
        if bearer_token:
            headers["Authorization"] = f"Bearer {bearer_token}"

        # Add additional headers if provided
        if additional_headers:
            try:
                extra_headers = json.loads(additional_headers)
                headers.update(extra_headers)
            except json.JSONDecodeError:
                return {"error": "Invalid JSON in additional_headers"}

        # Prepare request body
        json_body = None
        if body and method.upper() in ["POST", "PUT", "PATCH"]:
            try:
                json_body = json.loads(body)
            except json.JSONDecodeError:
                return {"error": "Invalid JSON in request body"}

        # Make the HTTP request
        try:
            with httpx.Client(timeout=30.0) as client:
                response = client.request(
                    method=method.upper(),
                    url=url,
                    json=json_body,
                    headers=headers,
                )
                response.raise_for_status()

                # Try to parse as JSON, fall back to text
                try:
                    return {
                        "status_code": response.status_code,
                        "data": response.json(),
                        "headers": dict(response.headers),
                    }
                except json.JSONDecodeError:
                    return {
                        "status_code": response.status_code,
                        "data": response.text,
                        "headers": dict(response.headers),
                    }

        except httpx.HTTPStatusError as e:
            return {
                "error": f"HTTP {e.response.status_code}: {e.response.text}",
                "status_code": e.response.status_code,
            }
        except httpx.RequestError as e:
            return {"error": f"Request failed: {e!s}"}
        except Exception as e:
            return {"error": f"Unexpected error: {e!s}"}
