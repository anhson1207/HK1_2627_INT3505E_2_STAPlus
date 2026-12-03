import { useCallback, useEffect, useRef, useState } from "react";
import { Client } from "@stomp/stompjs";
import { chatService } from "../services/chatService";
import { useAuthStore } from "../stores/authStore";
import type { ChatEventEnvelope } from "../types/chat";

export type SocketStatus = "connecting" | "connected" | "disconnected" | "reconnecting";
interface UseChatSocketOptions {
    onEvent?: (event: ChatEventEnvelope) => void;
    onConnected?: () => void;
    enabled?: boolean;
}

export function useChatSocket({ onEvent, onConnected, enabled = true }: UseChatSocketOptions = {}) {
    const token = useAuthStore((state) => state.token);
    const isAuthenticated = useAuthStore((state) => state.isAuthenticated);
    const [connection, setConnection] = useState<{ token: string | null; attempt: number; status: SocketStatus }>({ token: null, attempt: 0, status: "disconnected" });
    const [attempt, setAttempt] = useState(0);
    const callbacks = useRef({ onEvent, onConnected });
    useEffect(() => { callbacks.current = { onEvent, onConnected }; }, [onEvent, onConnected]);

    useEffect(() => {
        if (!enabled || !isAuthenticated || !token) return;
        let disposed = false;
        let client: Client | null = null;
        let timer: ReturnType<typeof setTimeout> | undefined;
        let failures = 0;

        function disconnect() {
            if (disposed) return;
            const previous = client;
            client = null;
            if (previous) void previous.deactivate();
            setConnection({ token, attempt, status: "reconnecting" });
            // Multiple close/error events must schedule only one new ticket request.
            if (timer) return;
            timer = setTimeout(() => {
                timer = undefined;
                void connect();
            }, Math.min(2000 * Math.pow(1.5, failures++), 30000));
        }

        async function connect() {
            try {
                const { ticket } = await chatService.getWsTicket();
                if (disposed) return;
                setConnection({ token, attempt, status: failures ? "reconnecting" : "connecting" });
                const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
                const rawWs = import.meta.env.VITE_WS_URL;
                const base = rawWs
                    ? rawWs.startsWith("/")
                        ? `${protocol}//${window.location.host}${rawWs}`
                        : rawWs
                    : `${protocol}//${window.location.hostname || "localhost"}:8086/ws/chat`;
                const next = new Client({
                    brokerURL: `${base}?ticket=${encodeURIComponent(ticket)}`,
                    reconnectDelay: 0,
                    heartbeatIncoming: 10000,
                    heartbeatOutgoing: 10000,
                    debug: () => {},
                    onConnect: () => {
                        if (disposed || client !== next) { void next.deactivate(); return; }
                        failures = 0;
                        setConnection({ token, attempt, status: "connected" });
                        next.subscribe("/user/queue/events", (message) => {
                            if (disposed || client !== next) return;
                            try { callbacks.current.onEvent?.(JSON.parse(message.body) as ChatEventEnvelope); }
                            catch (error) { console.error("[useChatSocket] Invalid event", error); }
                        });
                        callbacks.current.onConnected?.();
                    },
                    onStompError: () => { if (client === next) disconnect(); },
                    onWebSocketClose: () => { if (client === next) disconnect(); },
                });
                client = next;
                next.activate();
            } catch (error) {
                if (!disposed) { console.warn("[useChatSocket] Connection failed", error); disconnect(); }
            }
        }
        void connect();
        const close = () => { if (client) void client.deactivate(); };
        window.addEventListener("beforeunload", close);
        return () => {
            disposed = true;
            clearTimeout(timer);
            window.removeEventListener("beforeunload", close);
            close();
        };
    }, [enabled, isAuthenticated, token, attempt]);

    const status: SocketStatus = !enabled || !isAuthenticated || !token
        ? "disconnected" : connection.token === token && connection.attempt === attempt ? connection.status : "connecting";
    const reconnect = useCallback(() => setAttempt((value) => value + 1), []);
    return { status, isConnected: status === "connected", isReconnecting: status === "reconnecting", reconnect };
}
