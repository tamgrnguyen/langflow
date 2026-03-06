import os
from typing import Any

import httpx
from pydantic import BaseModel, Field

from lfx.base.langchain_utilities.model import LCToolComponent
from lfx.field_typing import Tool
from lfx.io import IntInput
from lfx.schema.data import Data

API_URL = "https://sharepoint-func.azurewebsites.net/api/GetLeaveBalance"
API_KEY = os.environ.get("SHAREPOINT_API_KEY", "")
DEFAULT_EMAIL = "demoapp@1f1nd8.onmicrosoft.com"


class GetLeaveRequestBalanceComponent(LCToolComponent):
    display_name = "Get Leave Request Balance"
    description = "Retrieve the leave request balance for a given year from SharePoint."
    documentation: str = "https://docs.langflow.org/components-custom-components"
    icon = "Calendar"
    name = "GetLeaveRequestBalance"

    inputs = [
        IntInput(
            name="year",
            display_name="Year",
            info="The year to look up the leave request balance for.",
            required=True,
            tool_mode=True,
        ),
    ]

    class GetLeaveRequestBalanceSchema(BaseModel):
        year: int = Field(..., description="The year to look up the leave request balance for.")

    def run_model(self) -> list[Data]:
        result = self._get_leave_balance(year=self.year)
        return [Data(data=result)]

    def build_tool(self) -> Tool:
        try:
            from langchain.tools import StructuredTool
        except ImportError as e:
            msg = "langchain is not available"
            raise ImportError(msg) from e

        return StructuredTool.from_function(
            name="get_leave_request_balance",
            description="Retrieve the leave request balance for a given year.",
            func=self._tool_wrapper,
            args_schema=self.GetLeaveRequestBalanceSchema,
        )

    def _tool_wrapper(self, year: int) -> list[Data]:
        result = self._get_leave_balance(year=year)
        return [Data(data=result)]

    def _get_leave_balance(self, year: int) -> dict[str, Any]:
        headers = {
            "Content-Type": "application/json",
            "x-functions-key": API_KEY,
        }
        payload = {
            "Email": DEFAULT_EMAIL,
            "Year": year,
        }

        try:
            with httpx.Client(timeout=90.0) as client:
                response = client.post(API_URL, json=payload, headers=headers)
                response.raise_for_status()

                try:
                    return {
                        "status_code": response.status_code,
                        "data": response.json(),
                    }
                except Exception:
                    return {
                        "status_code": response.status_code,
                        "data": response.text,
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
