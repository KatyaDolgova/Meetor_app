import { apiFetch, getErrorMessage } from './client';

export type AIChat = {
	id: string;
	title: string;
	created_at: string;
};

export type AIChatExchange = {
	id: string;
	question: string;
	answer: string | null;
	source_title: string;
	lesson_id: string | null;
	citations: { segment: number; quote: string; start: number }[];
};

export type AIChatDetail = AIChat & {
	sources: { id: string; lesson_id: string | null; title: string; is_available: boolean }[];
	history: AIChatExchange[];
};

async function request<T>(token: string, path: string, body?: object): Promise<T> {
	const response = await apiFetch(`/ai-chats${path}`, {
		method: body ? 'POST' : 'GET',
		headers: { Authorization: `Bearer ${token}`, 'Content-Type': 'application/json' },
		body: body ? JSON.stringify(body) : undefined,
	});
	if (!response.ok) {
		throw new Error(getErrorMessage(await response.json().catch(() => null)));
	}
	return response.json();
}

export const listAIChats = (token: string) => request<AIChat[]>(token, '');
export const createAIChat = (token: string, lessonId: string) =>
	request<AIChatDetail>(token, '', { lesson_id: lessonId });
export const getAIChat = (token: string, chatId: string) =>
	request<AIChatDetail>(token, `/${chatId}`);
export const askAIChat = (token: string, chatId: string, question: string) =>
	request<AIChatExchange>(token, `/${chatId}/questions`, { question });
