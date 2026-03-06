import httpx
from langflow.services.database.models.user.crud import get_user_by_id

from lfx.custom.custom_component.component import Component
from lfx.io import IntInput, MessageTextInput, Output, SecretStrInput
from lfx.schema.message import Message
from lfx.services.deps import session_scope


class HyperLegalAgentComponent(Component):
    display_name = "HyperLegal"
    description = "HyperLegal is your companion to help you answer every question related to Vietnamese Law."
    documentation: str = "https://docs.langflow.org/components-custom-components"
    icon = "scale"
    name = "HyperLegalAgent"

    inputs = [
        MessageTextInput(
            name="question",
            display_name="Question",
            info="The question to ask the HyperLegal agent.",
            tool_mode=True,
        ),
        SecretStrInput(
            name="bearer_token",
            display_name="Bearer Token",
            info="Bearer token for HyperAI API authentication.",
            required=True,
        ),
    ]
    
    conversation_id: int = 24457
    assistant_id: int = 144
    #assistant_agent_id: 34

    outputs = [
        Output(display_name="Answer", name="answer", method="ask_hyperlegal_agent"),
    ]

    async def ask_hyperlegal_agent(self) -> Message:
        """Ask a question to the HyperLegal Agent and return the answer."""
        # Set initial status to show processing has started
        self.status = "Processing your question..."
        
        # Validate input
        if not self.question or not self.question.strip():
            error_message = "Question cannot be empty"
            self.status = error_message
            return Message(text=error_message)

        # Get user email from database
        user_email = None
        try:
            if self.user_id:
                async with session_scope() as db:
                    current_user = await get_user_by_id(db, self.user_id)
                    if current_user and current_user.email:
                        user_email = current_user.email
        except Exception as e:
            self.log(f"Warning: Could not retrieve user email: {e!s}")

        # Use a default email if user email is not available
        if not user_email:
            user_email = "tam.nguyen@datatyk.com"  # Fallback email

        try:
            # Get or fetch assistant ID
            assistantId = self.assistant_id
            #assistantAgentId = self.assistant_agent_id
            
            # If assistant_id is not provided or is 0, fetch the first available assistant
            if assistantId is None or assistantId == 0:
                self.status = "Fetching assistant information..."
                self.log("No assistant ID provided. Fetching available assistants...")
                fetch_assistants_url = "https://aiadmin.hyperai.com.vn/api/v1/assistants"
                fetch_headers = {
                    "Authorization": f"Bearer {self.bearer_token}",
                }
                
                async with httpx.AsyncClient(timeout=90.0) as client:
                    fetch_response = await client.get(fetch_assistants_url, headers=fetch_headers)
                    fetch_response.raise_for_status()
                    
                    # Parse the response to get assistant ID
                    fetch_data = fetch_response.json()
                    
                    if fetch_data.get("success") and "data" in fetch_data:
                        assistants = fetch_data["data"]
                        
                        if assistants and len(assistants) > 0:
                            first_assistant = assistants[0]
                            
                            # Extract the assistant ID from the first assistant object
                            if isinstance(first_assistant, dict) and "id" in first_assistant:
                                assistantId = first_assistant["id"]
                                assistant_name = first_assistant.get("name", "Unknown")
                                self.log(f"Successfully fetched assistant ID: {assistantId} (Name: {assistant_name})")
                            else:
                                error_message = "Failed to retrieve assistant ID from API response"
                                self.status = error_message
                                return Message(text=f"Error: {error_message}")
                        else:
                            error_message = "No assistants available in the API response"
                            self.status = error_message
                            return Message(text=f"Error: {error_message}")
                    else:
                        error_message = "Invalid response format from assistants API"
                        self.status = error_message
                        return Message(text=f"Error: {error_message}")
            
            # Get or create conversation ID
            conversationId = self.conversation_id
            
            # If conversation_id is not provided or is 0, create a new conversation
            if conversationId is None or conversationId == 0:
                self.status = "Creating new conversation..."
                self.log("No conversation ID provided. Creating a new conversation...")
                create_conversation_url = "https://aiadmin.hyperai.com.vn/api/v1/conversations"
                create_headers = {
                    "Authorization": f"Bearer {self.bearer_token}",
                    "Content-Type": "application/json",
                }
                create_body = {
                    "assistantId": assistantId,
                    "channel": "website",
                    "email": user_email,
                }
                
                async with httpx.AsyncClient(timeout=90.0) as client:
                    create_response = await client.post(create_conversation_url, headers=create_headers, json=create_body)
                    create_response.raise_for_status()
                    
                    # Parse the response to get conversation ID
                    create_data = create_response.json()
                    
                    if create_data.get("success") and "data" in create_data:
                        data = create_data["data"]
                        
                        # Check if data is a dict with an id field, or just an integer
                        if isinstance(data, dict):
                            conversationId = data.get("id")
                        elif isinstance(data, int):
                            conversationId = data
                        else:
                            conversationId = None
                        
                        if conversationId:
                            self.log(f"Successfully created conversation with ID: {conversationId}")
                        else:
                            error_message = "Failed to retrieve conversation ID from API response"
                            self.status = error_message
                            return Message(text=f"Error: {error_message}")
                    else:
                        error_message = "Invalid response format from conversation creation API"
                        self.status = error_message
                        return Message(text=f"Error: {error_message}")
            
            # Sending question to HyperLegal...
            self.status = "Sending your question to HyperLegal..."
            
            # API configuration
            url = f"https://aiadmin.hyperai.com.vn/api/v1/conversations/{conversationId}/messages"
            headers = {
                "Authorization": f"Bearer {self.bearer_token}",
                "Content-Type": "application/json",
            }
            body = {
                "channel": "website",
                "assistantId": assistantId,
                "message": self.question,
                "email": user_email,
                "stream": False,  # Changed to False for simpler response handling
            }

            # Make the API request
            async with httpx.AsyncClient(timeout=90.0) as client:
                response = await client.post(url, headers=headers, json=body)
                response.raise_for_status()

                # Parse the response
                response_data = response.json()
                
                # Log the full response for debugging
                self.log(f"API Response: {response_data}")

                # Extract the content from the response
                if response_data.get("success") and "data" in response_data:
                    content = response_data["data"].get("content", "")
                    
                    # Set status for UI feedback
                    self.status = "Response received successfully"

                    # Return just the content string
                    return Message(text=content)
                else:
                    error_message = "Invalid response format from HyperLegal Agent API"
                    self.status = error_message
                    return Message(text=f"Error: {error_message}")

        except httpx.HTTPStatusError as e:
            error_message = f"HTTP error occurred: {e.response.status_code} - {e.response.text}"
            self.status = error_message
            self.log(error_message)
            return Message(text=error_message)
        except httpx.TimeoutException as e:
            error_message = f"Request timeout: {e!s}"
            self.status = error_message
            self.log(error_message)
            return Message(text=error_message)
        except httpx.RequestError as e:
            error_message = f"Request error occurred: {e!s}"
            self.status = error_message
            self.log(error_message)
            return Message(text=error_message)
        except Exception as e:
            error_message = f"Error calling HyperLegal Agent API: {e!s}"
            self.status = error_message
            self.log(error_message)
            return Message(text=error_message)
