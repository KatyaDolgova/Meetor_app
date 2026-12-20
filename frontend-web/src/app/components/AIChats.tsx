import { useEffect, useId, useRef, useState, type FormEvent } from 'react';
import { ArrowLeft, Bot, FileAudio, Send } from 'lucide-react';
import { Link, useParams } from 'react-router';
import { askAIChat, getAIChat, listAIChats, type AIChat, type AIChatDetail } from '../../api/aiChats';
import { formatTimecode } from './Lessons';
import { Button } from './ui/button';
import { Label } from './ui/label';
import { Textarea } from './ui/textarea';

function ChatList({ token, chatId }: { token: string; chatId?: string }) {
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

	if (error) return <p role='alert' className='p-4 text-red-600 dark:text-red-300'>{error}</p>;
	if (!chats) return <p role='status' className='p-4'>Загружаем чаты…</p>;
	if (!chats.length) {
		return <p className='p-4 text-sm text-muted-foreground'>Чтобы начать, откройте готовую расшифровку в <Link className='underline' to='/lessons'>«Записях уроков»</Link> и нажмите «Обсудить с ИИ».</p>;
	}
	return (
		<ul className='divide-y divide-gray-100 dark:divide-gray-700'>
			{chats.map((chat) => (
				<li key={chat.id}>
					<Link
						aria-current={chatId === chat.id ? 'page' : undefined}
						className='flex items-center gap-3 border-l-4 border-transparent px-3 py-3 hover:bg-gray-50 aria-[current=page]:border-blue-600 aria-[current=page]:bg-blue-50 dark:hover:bg-gray-700/50 dark:aria-[current=page]:bg-blue-900/30'
						to={`/ai-assistant/${chat.id}`}
					>
						<span className='grid size-9 shrink-0 place-items-center rounded-full bg-blue-100 text-blue-700 dark:bg-blue-900/40 dark:text-blue-300'>
							<Bot aria-hidden='true' className='size-5' />
						</span>
						<span className='min-w-0 wrap-break-word text-sm font-medium'>{chat.title}</span>
					</Link>
				</li>
			))}
		</ul>
	);
}

function ChatConversation({ token, chatId }: { token: string; chatId: string }) {
	const inputId = useId();
	const historyRef = useRef<HTMLDivElement>(null);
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
	const historyLength = chat?.history.length;

	useEffect(() => {
		const history = historyRef.current;
		if (history) history.scrollTop = history.scrollHeight;
	}, [historyLength]);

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
		return (
			<div className='space-y-3 p-4'>
				<Link className='text-sm underline lg:hidden' to='/ai-assistant'>Все ИИ-чаты</Link>
				{error
					? <p role='alert' className='text-red-600 dark:text-red-300'>{error}</p>
					: <p role='status'>Загружаем историю…</p>}
			</div>
		);
	}

	return (
		<>
			<header className='flex shrink-0 items-center gap-2 border-b border-gray-200 bg-white px-3 py-3 dark:border-gray-700 dark:bg-gray-800 sm:px-4'>
				<Link className='grid size-9 shrink-0 place-items-center rounded-md hover:bg-gray-100 dark:hover:bg-gray-700 lg:hidden' to='/ai-assistant' aria-label='Все ИИ-чаты'>
					<ArrowLeft aria-hidden='true' className='size-5' />
				</Link>
				<div className='min-w-0'>
					<h1 className='truncate text-lg font-semibold sm:text-xl' title={chat.title}>{chat.title}</h1>
					<ul className='mt-1 space-y-1 text-sm text-muted-foreground'>
						{chat.sources.map((source) => (
							<li key={source.id} className='flex items-center gap-2'>
								<FileAudio aria-hidden='true' className='size-4 shrink-0' />
								{source.is_available && source.lesson_id
									? <Link className='wrap-break-word underline underline-offset-4' title={source.title} to={`/lessons?lesson=${source.lesson_id}`}>Открыть расшифровку{source.title !== chat.title && ` · ${source.title}`}</Link>
									: <span className='wrap-break-word'>{source.title === chat.title ? 'Расшифровка недоступна' : `${source.title} (недоступен)`}</span>}
							</li>
						))}
					</ul>
				</div>
			</header>
			<div ref={historyRef} className='min-h-0 flex-1 overflow-y-auto px-3 py-5 sm:px-6'>
				{historyLength === 0 && available && (
					<p className='py-8 text-center text-sm text-muted-foreground'>Задайте первый вопрос по расшифровке урока.</p>
				)}
				<ol className='space-y-6' aria-label='История диалога' aria-live='polite'>
					{chat.history.map((exchange) => (
						<li key={exchange.id} className='flex flex-col gap-3'>
							<p className='max-w-[90%] self-end rounded-2xl rounded-br-none bg-blue-600 px-4 py-2.5 whitespace-pre-wrap wrap-break-word text-white'>
								<span className='sr-only'>Вы: </span>{exchange.question}
							</p>
							<div className='w-fit max-w-full self-start space-y-2 rounded-2xl rounded-bl-none bg-white px-4 py-3 shadow-sm dark:bg-gray-800'>
								<div className='flex items-center gap-2 text-sm font-semibold'>
									<Bot aria-hidden='true' className='size-4 text-blue-600 dark:text-blue-300' />
									ИИ-помощник
								</div>
								<p className='whitespace-pre-wrap wrap-break-word'>{exchange.answer ?? 'В расшифровке недостаточно сведений.'}</p>
								{exchange.citations.map((citation, index) => (
									<blockquote key={index} className='rounded-md border-l-2 border-blue-300 bg-gray-50 p-2 wrap-break-word text-sm text-muted-foreground dark:border-blue-700 dark:bg-gray-900/60'>
										{exchange.lesson_id ? (
											<Link
												className='font-medium text-blue-700 underline underline-offset-2 dark:text-blue-300'
												to={`/lessons?lesson=${exchange.lesson_id}&segment=${citation.segment}`}
												aria-label={`${exchange.source_title}, реплика на ${formatTimecode(citation.start)}`}
											>
												{formatTimecode(citation.start)}
											</Link>
										) : <span>{formatTimecode(citation.start)}</span>}
										{' '}{citation.quote}
									</blockquote>
								))}
							</div>
						</li>
					))}
				</ol>
			</div>
			<footer className='shrink-0 border-t border-gray-200 bg-white p-3 dark:border-gray-700 dark:bg-gray-800 sm:px-4'>
				{available ? (
					<form onSubmit={submit} className='space-y-2'>
						<Label htmlFor={inputId}>Вопрос по уроку</Label>
						<Textarea
							id={inputId}
							rows={2}
							className='max-h-[25dvh] resize-none overflow-y-auto rounded-xl border-gray-200 bg-gray-50 dark:border-gray-600 dark:bg-gray-700'
							value={question}
							readOnly={pending}
							onChange={(event) => setQuestion(event.target.value)}
							aria-describedby={`${inputId}-cloud`}
						/>
						<div className='flex flex-wrap items-center justify-between gap-2'>
							<p id={`${inputId}-cloud`} className='text-xs text-muted-foreground'>
								Вопрос и найденные фрагменты расшифровки будут отправлены в Groq.
							</p>
							<Button className='ml-auto bg-blue-600 text-white hover:bg-blue-700' size='sm' type='submit' disabled={pending || !question.trim()}>
								<Send aria-hidden='true' />
								{pending ? 'Ищем ответ…' : 'Спросить'}
							</Button>
						</div>
						{pending && <p role='status' className='sr-only'>Ищем ответ в расшифровке…</p>}
					</form>
				) : <p className='text-sm text-muted-foreground'>Расшифровка недоступна. Ранее полученные ответы сохранены.</p>}
				{error && <p role='alert' className='mt-2 text-sm text-red-600 dark:text-red-300'>{error}</p>}
			</footer>
		</>
	);
}

export default function AIChats() {
	const { chatId } = useParams();
	const token = localStorage.getItem('token') ?? '';

	return (
		<div className='flex h-full min-h-0 bg-gray-50 dark:bg-gray-900'>
			<aside className={`${chatId ? 'hidden lg:flex' : 'flex'} min-h-0 w-full shrink-0 flex-col overflow-y-auto border-gray-200 bg-white dark:border-gray-700 dark:bg-gray-800 lg:w-60 lg:border-r xl:w-80`} aria-label='Список ИИ-чатов'>
				<h2 className='border-b border-gray-200 px-4 py-4 text-lg font-semibold dark:border-gray-700'>ИИ-чаты</h2>
				<ChatList token={token} chatId={chatId} />
			</aside>
			<section className={`${chatId ? 'flex' : 'hidden lg:flex'} min-h-0 min-w-0 flex-1 flex-col`} aria-label='Диалог с ИИ'>
				{chatId ? (
					<ChatConversation key={chatId} token={token} chatId={chatId} />
				) : (
					<p className='m-auto p-4 text-center text-sm text-muted-foreground'>Выберите чат из списка.</p>
				)}
			</section>
		</div>
	);
}
