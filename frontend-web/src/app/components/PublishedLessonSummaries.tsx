import { useEffect, useState } from 'react';
import {
	listPublishedLessonSummaries,
	type LessonSummaryPoint,
	type PublishedLessonSummary,
} from '../../api/lessons';
import { Button } from './ui/button';

type CitationNavigation = {
	formatTimecode: (seconds: number) => string;
	onOpenCitation: (segment: number) => void;
};

export function SummaryPoints({
	points,
	formatTimecode,
	onOpenCitation,
}: CitationNavigation & { points: LessonSummaryPoint[] }) {
	return (
		<ul className='space-y-3 pt-2'>
			{points.map((point, index) => (
				<li key={index} className='flex items-start gap-3'>
					<button
						type='button'
						className='shrink-0 cursor-pointer text-sm font-medium text-blue-700 underline dark:text-blue-300'
						aria-label={`Перейти к реплике на ${formatTimecode(point.start)}`}
						onClick={() => onOpenCitation(point.segment)}
					>
						{formatTimecode(point.start)}
					</button>
					<p className='min-w-0 wrap-break-word'>{point.text}</p>
				</li>
			))}
		</ul>
	);
}

type PublishedLessonSummariesProps = CitationNavigation & {
	token: string;
	lessonId: string;
};

export function PublishedLessonSummaries({
	token,
	lessonId,
	formatTimecode,
	onOpenCitation,
}: PublishedLessonSummariesProps) {
	const [summaries, setSummaries] = useState<PublishedLessonSummary[]>([]);
	const [loading, setLoading] = useState(true);
	const [error, setError] = useState('');
	const [refresh, setRefresh] = useState(0);

	useEffect(() => {
		let disposed = false;
		setLoading(true);
		setError('');
		async function load() {
			try {
				const result = await listPublishedLessonSummaries(token, lessonId);
				if (!disposed) setSummaries(result.filter((summary) => !summary.is_own));
			} catch (err) {
				if (disposed) return;
				setSummaries([]);
				setError(err instanceof Error ? err.message : 'Не удалось загрузить опубликованные конспекты.');
			} finally {
				if (!disposed) setLoading(false);
			}
		}
		void load();
		return () => { disposed = true; };
	}, [token, lessonId, refresh]);

	return (
		<section className='space-y-3 rounded-lg border p-4 dark:border-gray-700' aria-busy={loading}>
			<div className='flex flex-wrap items-center justify-between gap-2'>
				<h3 className='font-semibold'>Опубликованные конспекты</h3>
				<Button type='button' variant='outline' size='sm' disabled={loading} onClick={() => setRefresh((value) => value + 1)}>
					Обновить список
				</Button>
			</div>
			{loading && <p role='status' className='text-sm text-gray-600 dark:text-gray-300'>Загружаем конспекты…</p>}
			{error && <p role='alert' className='text-sm text-red-700 dark:text-red-300'>{error}</p>}
			{!loading && !error && summaries.length === 0 && (
				<p className='text-sm text-gray-600 dark:text-gray-300'>Пока нет конспектов от других участников.</p>
			)}
			{!loading && summaries.map((summary) => (
				<article key={summary.id} className='rounded-md border p-3 dark:border-gray-700'>
					<h4 className='font-medium'>{summary.creator_name ?? 'Участник урока'}</h4>
					<SummaryPoints
						points={summary.points}
						formatTimecode={formatTimecode}
						onOpenCitation={onOpenCitation}
					/>
				</article>
			))}
		</section>
	);
}
