import React, { useState, useEffect } from 'react';

import { ChatKit, useChatKit } from "@openai/chatkit-react";
import { CHATKIT_API_DOMAIN_KEY, CHATKIT_API_URL } from "../lib/config";

function RoomChat({ roomId }: { roomId: string | null }) {
    const chatkit = useChatKit({
        api: {
            url: CHATKIT_API_URL,
            domainKey: CHATKIT_API_DOMAIN_KEY,
        },
        composer: {
            attachments: { enabled: false },
        },
        initialThread: roomId,
    });

    useEffect(() => {
        if (roomId) {
            chatkit.setThreadId(roomId);
        }
    }, [roomId, chatkit]);

    return (
        <div id='chat_window' className="relative pb-8 flex h-[80vh] w-full rounded-2xl flex-col overflow-hidden bg-white shadow-sm transition-colors dark:bg-slate-900">
            <div className="flex-1 overflow-hidden relative">
                <ChatKit id='txt_chat' control={chatkit.control} className="block h-full w-full" />
            </div>
        </div>
    );
}

export function ChatKitList() {
    const [currentRoomId, setCurrentRoomId] = useState<string | null>(null);

    const [rooms] = useState([
        { id: 'room1', name: 'Budget' },
        { id: 'room2', name: 'Facility and Resources' },
        { id: 'room3', name: 'Letter of Support' },
        { id: 'room4', name: 'Project Summary' },
        { id: 'room5', name: 'Specific Aims' },
        { id: 'room6', name: 'Plan_Commercialization' },
        { id: 'room7', name: 'Plan_research_strategy' },
    ]);

    const handleRoomChange = (roomId: string) => {
        setCurrentRoomId(roomId);
    };

    const renderRoomLinks = () => {
        return rooms.map((room) => (
            <li key={room.id}>
                <button
                    className={currentRoomId === room.id ? "active" : ""}
                    onClick={() => handleRoomChange(room.id)}
                >
                    {room.name}
                </button>
            </li>
        ));
    };

    return (
        <div className="chat-layout">
            <div className="flex w-full h-screen">
                <div className="w-[250px] border-r border-[#ccc] p-4 flex-shrink-0">
                    <h2 className="text-xl font-bold mb-4">Chat Rooms</h2>
                    <ul className="room-links space-y-2">
                        {renderRoomLinks()}
                    </ul>
                </div>
                <div className="flex-1 p-4 flex flex-col">
                    <h1 className="text-2xl font-bold mb-4">
                        {currentRoomId ? rooms.find(r => r.id === currentRoomId)?.name : "Select a Room"}
                    </h1>
                    <div className="flex-1 overflow-hidden">
                        {currentRoomId ? (
                            <RoomChat key={currentRoomId} roomId={currentRoomId} />
                        ) : (
                            <div className="text-gray-500">Please select a room to start chatting.</div>
                        )}
                    </div>
                </div>
            </div>
        </div>
    );
};
