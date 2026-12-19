import { useId, useState, type FormEvent } from 'react';
import { askLessonQuestion, type LessonAnswer } from '../../api/lessons';
import { Button } from './ui/button';
import { Label } from './ui/label';
import { Textarea } from './ui/textarea';

type LessonQuestionProps = {
	token: string;
	lessonId: string;
	formatTimecode: (seconds: number) => string;
	onOpenCitation: (segment: number) => void;
};

export function LessonQuestion({
	token,
	lessonId,
	formatTimecode,
	onOpenCitation,
}: LessonQuestionProps) {
	const inputId = useId();
	const [question, setQuestion] = useState('');
	const [answer, setAnswer] = useState<LessonAnswer | null>(null);
	const [pending, setPending] = useState(false);
	const [error, setError] = useState('');

	async function submit(event: FormEvent<HTMLFormElement>) {
		event.preventDefault();
		const text = question.trim();
		if (!text || pending) return;
		setPending(true);
		setAnswer(null);
		setError('');
		try {
			setAnswer(await askLessonQuestion(token, lessonId, text));
		} catch (err) {
			setError(err instanceof Error ? err.message : 'Не удалось получить ответ.');
		} finally {
			setPending(false);
		}
	}

	return (
		<section className='space-y-3 rounded-lg border p-4 dark:border-gray-700'>
			<h3 className='font-semibold'>Вопрос по уроку</h3>
			<form onSubmit={submit} className='space-y-3'>
				<Label htmlFor={inputId}>Что вы хотите узнать из этого урока?</Label>
				<Textarea
					id={inputId}
					rows={2}
					value={question}
					onChange={(event) => {
						setQuestion(event.target.value);
						setAnswer(null);
						setError('');
					}}
					aria-describedby={`${inputId}-cloud`}
					readOnly={pending}
				/>
				<p id={`${inputId}-cloud`} className='text-sm text-gray-600 dark:text-gray-300'>
					Вопрос и найденные фрагменты расшифровки будут отправлены в Groq.
				</p>
				<Button type='submit' disabled={pending || !question.trim()}>Спросить</Button>
			</form>
			<div aria-live='polite' className='space-y-3'>
				{pending && <p className='text-sm text-gray-600 dark:text-gray-300'>Ищем ответ в расшифровке…</p>}
				{answer && (
					<>
						<p className='whitespace-pre-wrap wrap-break-word'>
							{answer.answer ?? 'В расшифровке недостаточно сведений.'}
						</p>
						{answer.citations.length > 0 && (
							<ul className='space-y-2'>
								{answer.citations.map((citation, index) => (
									<li key={index} className='flex items-start gap-3'>
										<button
											type='button'
											className='shrink-0 cursor-pointer text-sm font-medium text-blue-700 underline dark:text-blue-300'
											aria-label={`Перейти к реплике на ${formatTimecode(citation.start)}`}
											onClick={() => onOpenCitation(citation.segment)}
										>
											{formatTimecode(citation.start)}
										</button>
										<blockquote className='min-w-0 wrap-break-word text-sm text-gray-700 dark:text-gray-300'>
											{citation.quote}
										</blockquote>
									</li>
								))}
							</ul>
						)}
					</>
				)}
			</div>
			{error && <p role='alert' className='text-sm text-red-700 dark:text-red-300'>{error}</p>}
		</section>
	);
}
