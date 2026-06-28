export async function getChatKitSessionToken(
  
): Promise<string> {
  const response = await fetch("https://api.openai.com/v1/chatkit/sessions", {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      "OpenAI-Beta": "chatkit_beta=v1",
      Authorization: "Bearer " + import.meta.env.VITE_OPENAI_API_SECRET_KEY,
    },
    body: JSON.stringify({
      workflow: { id: "wf_698404746ef0819088129c960211fd89051871ba94ea486b" },
      
    }),
  });


  const payload = (await response.json().catch(() => ({}))) as {
    client_secret?: string;
    error?: string;
  };

  if (!response.ok) {
    throw new Error(payload.error ?? "Failed to create session");
  }

  if (!payload.client_secret) {
    throw new Error("Missing client secret in response");
  }

  return payload.client_secret;
  
}

