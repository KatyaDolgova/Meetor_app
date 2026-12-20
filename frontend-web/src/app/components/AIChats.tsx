import { useEffect, useId, useState, type FormEvent } from 'react';
import { Link, useParams } from 'react-router';
import { askAIChat, getAIChat, listAIChats, type AIChat, type AIChatDetail } from '../../api/aiChats';
import { formatTimecode } from './Lessons';
import { Button } from './ui/button';
import { Label } from './ui/label';
import { Textarea } from './ui/textarea';

function ChatList({ token }: { token: string }) {
	const [chats, setChats] = useState<AIChat[] | null>(null);
	const [error, setError] = useState('');

	useEffect(() => {
		let active = true;
		listAIChats(token).then(
			(result) => { if (active) setChats(result); },
			(err: Error) => { if (active) setError(err.message); },
		);
		return () => { active = false; };
	}, [token]);

	if (error) return <p role='alert' className='text-red-600 dark:text-red-300'>{error}</p>;
	if (!chats) return <p role='status'>Загружаем чаты…</p>;
	if (!chats.length) {
		return <p>Чтобы начать, откройте готовую расшифровку в <Link className='underline' to='/lessons'>«Записях уроков»</Link> и нажмите «Обсудить с ИИ».</p>;
	}
	return (
		<ul className='space-y-2'>
			{chats.map((chat) => (
				<li key={chat.id}>
					<Link className='block rounded-lg border p-4 hover:bg-accent wrap-break-word' to={`/ai-assistant/${chat.id}`}>
						{chat.title}
					</Link>
				</li>
			))}
		</ul>
	);
}

function ChatConversation({ token, chatId }: { token: string; chatId: string }) {
	const inputId = useId();
	const [chat, setChat] = useState<AIChatDetail | null>(null);
	const [question, setQuestion] = useState('');
	const [pending, setPending] = useState(false);
	const [error, setError] = useState('');

	useEffect(() => {
		let active = true;
		getAIChat(token, chatId).then(
			(result) => { if (active) setChat(result); },
			(err: Error) => { if (active) setError(err.message); },
		);
		return () => { active = false; };
	}, [token, chatId]);

	const available = chat?.sources.some((source) => source.is_available);

	async function submit(event: FormEvent<HTMLFormElement>) {
		event.preventDefault();
		const text = question.trim();
		if (!text || pending || !available) return;
		setPending(true);
		setError('');
		try {
			const exchange = await askAIChat(token, chatId, text);
			setChat((current) => current && { ...current, history: [...current.history, exchange] });
			setQuestion('');
		} catch (err) {
			setError(err instanceof Error ? err.message : 'Не удалось получить ответ.');
		} finally {
			setPending(false);
		}
	}

	if (!chat) {
		return error
			? <p role='alert' className='text-red-600 dark:text-red-300'>{error}</p>
			: <p role='status'>Загружаем историю…</p>;
	}

	return (
		<div className='space-y-5'>
			<h2 className='text-xl font-semibold wrap-break-word'>{chat.title}</h2>
			<ul className='text-sm text-muted-foreground'>
				{chat.sources.map((source) => (
					<li key={source.id} className='wrap-break-word'>
						Источник: {source.is_available && source.lesson_id
							? <Link className='underline' to={`/lessons?lesson=${source.lesson_id}`}>{source.title}</Link>
							: <>{source.title} (недоступен)</>}
					</li>
				))}
			</ul>
			<ol className='space-y-4' aria-live='polite'>
				{chat.history.map((exchange) => (
					<li key={exchange.id} className='space-y-3 rounded-lg border p-4'>
						<p className='whitespace-pre-wrap wrap-break-word font-semibold'>{exchange.question}</p>
						<p className='whitespace-pre-wrap wrap-break-word'>{exchange.answer ?? 'В расшифровке недостаточно сведений.'}</p>
						{exchange.citations.map((citation, index) => (
							<blockquote key={index} className='wrap-break-word border-l-2 pl-3 text-sm text-muted-foreground'>
								{exchange.lesson_id ? (
									<Link
										className='underline'
										to={`/lessons?lesson=${exchange.lesson_id}&segment=${citation.segment}`}
										aria-label={`${exchange.source_title}, реплика на ${formatTimecode(citation.start)}`}
									>
										{formatTimecode(citation.start)}
									</Link>
								) : <span>{formatTimecode(citation.start)}</span>}
								{' '}{citation.quote}
							</blockquote>
						))}
					</li>
				))}
			</ol>
			{available ? (
				<form onSubmit={submit} className='space-y-3'>
					<Label htmlFor={inputId}>Вопрос по уроку</Label>
					<Textarea
						id={inputId}
						rows={3}
						value={question}
						readOnly={pending}
						onChange={(event) => setQuestion(event.target.value)}
						aria-describedby={`${inputId}-cloud`}
					/>
					<p id={`${inputId}-cloud`} className='text-sm text-muted-foreground'>
						Вопрос и найденные фрагменты расшифровки будут отправлены в Groq.
					</p>
					<Button type='submit' disabled={pending || !question.trim()}>
						{pending ? 'Ищем ответ…' : 'Спросить'}
					</Button>
					{pending && <p role='status' className='sr-only'>Ищем ответ в расшифровке…</p>}
				</form>
			) : <p className='text-sm text-muted-foreground'>Расшифровка недоступна. Ранее полученные ответы сохранены.</p>}
			{error && <p role='alert' className='text-sm text-red-600 dark:text-red-300'>{error}</p>}
		</div>
	);
}

export default function AIChats() {
	const { chatId } = useParams();
	const token = localStorage.getItem('token') ?? '';

	return (
		<div className='mx-auto w-full min-w-0 max-w-4xl space-y-5'>
			<h1 className='text-2xl font-bold'>ИИ-чаты</h1>
			{chatId ? (
				<>
					<Link className='text-sm underline' to='/ai-assistant'>Все ИИ-чаты</Link>
					<ChatConversation key={chatId} token={token} chatId={chatId} />
				</>
			) : <ChatList token={token} />}
		</div>
	);
}
