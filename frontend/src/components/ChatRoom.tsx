import { useChatKit } from "@openai/chatkit-react";
import { useState } from "react";

export default function ChatRoom({ chatroomId }) {
  const [input, setInput] = useState("");

  const {
    messages,
    sendMessage,
    isLoading,
    error,
  } = useChatKit.control({
    chatroomId, // 👈 room identifier
  });

  if (isLoading) return <div>Loading chat…</div>;
  if (error) return <div>Error: {error.message}</div>;

  const handleSend = async () => {
    if (!input.trim()) return;

    await sendMessage({
      text: input,
    });

    setInput("");
  };

  return (
    <div style={{ display: "flex", flexDirection: "column", height: "100%" }}>
      {/* Header */}
      <div style={{ padding: 12, borderBottom: "1px solid #ddd" }}>
        <strong>Chat Room</strong>
      </div>

      {/* Messages */}
      <div style={{ flex: 1, padding: 12, overflowY: "auto" }}>
        {messages.map((msg) => (
          <div key={msg.id} style={{ marginBottom: 8 }}>
            <strong>{msg.role}:</strong> {msg.text}
          </div>
        ))}
      </div>

      {/* Input */}
      <div style={{ display: "flex", padding: 12, borderTop: "1px solid #ddd" }}>
        <input
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={(e) => e.key === "Enter" && handleSend()}
          placeholder="Type a message…"
          style={{ flex: 1, marginRight: 8 }}
        />
        <button onClick={handleSend}>Send</button>
      </div>
    </div>
  );
}
