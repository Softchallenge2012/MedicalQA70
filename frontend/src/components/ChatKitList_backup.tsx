import React, { useState, useEffect } from 'react';

import { ChatKit, useChatKit } from "@openai/chatkit-react";
import { CHATKIT_API_DOMAIN_KEY, CHATKIT_API_URL } from "../lib/config";

export function ChatKitList() {
    const [currentRoomId, setCurrentRoomId] = useState<string | null>(null);

    const [rooms, setRooms] = useState([
        { id: 'room1', name: 'Budget', requirement: '', sample: '', message: '' },
        { id: 'room2', name: 'Facility and Resources', requirement: '', sample: '', message: '' },
        { id: 'room3', name: 'Letter of Support', requirement: '', sample: '', message: '' },
        { id: 'room4', name: 'Project Summary', requirement: '', sample: '', message: '' },
        { id: 'room5', name: 'Specific Aims', requirement: '', sample: '', message: '' },
        { id: 'room6', name: 'Plan_Commercialization', requirement: '', sample: '', message: '' },
        { id: 'room7', name: 'Plan_research_strategy', requirement: '', sample: '', message: '' },
    ]);

    const [linkInput, setLinkInput] = useState('');
    const [sampleInput, setSampleInput] = useState('');
    const [messageInput, setMessageInput] = useState('');

    const chatkit = useChatKit({
        api: {
            url: CHATKIT_API_URL,
            domainKey: CHATKIT_API_DOMAIN_KEY,
        },
        composer: {
            attachments: { enabled: false },
        },
    });

    const handleRoomChange = (roomId: string) => {
        setCurrentRoomId(roomId);
        chatkit.setThreadId(roomId);
    };

    // Update inputs when room changes
    useEffect(() => {
        const currentRoom = rooms.find(r => r.id === currentRoomId);
        if (currentRoom) {
            setLinkInput(currentRoom.requirement);
            setSampleInput(currentRoom.sample);
            setMessageInput(currentRoom.message);
        }
    }, [currentRoomId]);

    const updateRequirement = (value: string) => {
        setLinkInput(value);
        if (currentRoomId) {
            setRooms(rooms.map(r => r.id === currentRoomId ? { ...r, requirement: value } : r));
        }
    };

    const updateSample = (value: string) => {
        setSampleInput(value);
        if (currentRoomId) {
            setRooms(rooms.map(r => r.id === currentRoomId ? { ...r, sample: value } : r));
        }
    };

    const updateMessage = (value: string) => {
        setMessageInput(value);
        if (currentRoomId) {
            setRooms(rooms.map(r => r.id === currentRoomId ? { ...r, message: value } : r));
        }
    };

    const handleSendMessage = async () => {
        if (!messageInput.trim()) return;

        let finalMessage = "";
        if (linkInput) {
            finalMessage += `Requirement:\n${linkInput}\n\n`;
        }
        if (sampleInput) {
            finalMessage += `Sample Output:\n${sampleInput}\n\n`;
        }
        finalMessage += `Question:\n${messageInput}`;

        await chatkit.sendUserMessage({ text: finalMessage });

        // Clear message input and update room state to empty
        setMessageInput('');
        if (currentRoomId) {
            setRooms(rooms.map(r => r.id === currentRoomId ? { ...r, message: '' } : r));
        }
    };

    const renderMessageList = () => {
        return (
            <div>

                <div id='chat_window' className="relative pb-8 flex h-[80vh] w-full rounded-2xl flex-col overflow-hidden bg-white shadow-sm transition-colors dark:bg-slate-900">
                    <div className="flex-1 overflow-hidden relative">
                        <ChatKit id='txt_chat' key={currentRoomId} control={chatkit.control} className="block h-full w-full" />
                    </div>

                    <div className="room-links space-y-2 mb-4">
                        <div className="flex gap-2">
                            <input
                                id='txt_requirement'
                                key={currentRoomId}
                                type='text'
                                className="relative flex w-full rounded-2xl border border-gray-300 px-3 py-2"
                                placeholder='Enter the link to the requirement'
                                value={linkInput}
                                onChange={(e) => updateRequirement(e.target.value)}
                            />
                        </div>
                    </div>
                    <div className="room-links space-y-2 mb-4">
                        <div className="flex gap-2">
                            <input
                                id='txt_sample'
                                key={currentRoomId}
                                type='text'
                                className="relative flex w-full rounded-2xl border border-gray-300 px-3 py-2"
                                placeholder='Enter the link to the sample'
                                value={sampleInput}
                                onChange={(e) => updateSample(e.target.value)}
                            />
                        </div>
                    </div>

                    <div className="p-4 border-t border-gray-200 dark:border-gray-700 bg-gray-50 dark:bg-slate-800">
                        <div className="flex gap-2">
                            <textarea
                                id='txt_message'
                                key={currentRoomId}
                                className="flex-1 rounded-lg border border-gray-300 p-2 resize-none focus:outline-none focus:ring-2 focus:ring-blue-500"
                                rows={3}
                                placeholder="Type your message..."
                                value={messageInput}
                                onChange={(e) => updateMessage(e.target.value)}
                                onKeyDown={(e) => {
                                    if (e.key === 'Enter' && !e.shiftKey) {
                                        e.preventDefault();
                                        handleSendMessage();
                                    }
                                }}
                            />
                            <button
                                className="bg-blue-600 text-white px-4 py-2 rounded-lg hover:bg-blue-700 disabled:opacity-50 self-end"
                                onClick={handleSendMessage}
                                disabled={!messageInput.trim()}
                            >
                                Send
                            </button>
                        </div>
                    </div>

                </div>

            </div>
        );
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
                        {renderMessageList()}
                    </div>
                </div>
            </div>
        </div>
    );
};

