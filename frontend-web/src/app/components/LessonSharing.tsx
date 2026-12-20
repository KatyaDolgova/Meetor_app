import { useEffect, useId, useRef, useState } from 'react';
import { Share2 } from 'lucide-react';
import {
	addParticipant,
	listContacts,
	listParticipants,
	removeParticipant,
	type Contact,
	type Participant,
} from '../../api/lessons';
import { Button, buttonVariants } from './ui/button';
import { Checkbox } from './ui/checkbox';
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle, DialogTrigger } from './ui/dialog';
import { Label } from './ui/label';

const contactName = (person: Contact | Participant) =>
	person.name?.trim() || `Пользователь №${person.user_id}`;

const formatAppointmentDate = (iso: string) =>
	new Date(iso).toLocaleDateString('ru-RU', {
		day: 'numeric',
		month: 'long',
		year: 'numeric',
	});

export type SharingFailure = { contact: Contact; message: string };

export async function shareWithContacts(token: string, lessonId: string, contacts: Contact[]) {
	const failures: SharingFailure[] = [];
	let participants: Participant[] | undefined;

	for (const contact of contacts) {
		try {
			participants = await addParticipant(token, lessonId, contact.user_id);
		} catch (error) {
			const message = error instanceof Error ? error.message : 'Не удалось выдать доступ';
			failures.push({ contact, message });
		}
	}

	return { participants, failures };
}

export function LessonContactPicker({
	token,
	selected,
	onChange,
	disabled,
	participants,
}: {
	token: string;
	selected: Contact[];
	onChange: (contacts: Contact[]) => void;
	disabled: boolean;
	participants?: Participant[];
}) {
	const pickerId = useId();
	const [contacts, setContacts] = useState<Contact[] | null>(null);
	const [loadError, setLoadError] = useState('');
	const [loadAttempt, setLoadAttempt] = useState(0);

	useEffect(() => {
		let cancelled = false;
		listContacts(token).then(
			(items) => {
				if (!cancelled) setContacts(items);
			},
			(error) => {
				if (!cancelled) setLoadError(error.message || 'Не удалось загрузить контакты');
			},
		);
		return () => {
			cancelled = true;
		};
	}, [token, loadAttempt]);

	const participantIds = new Set(participants?.map((person) => person.user_id));
	const selectedIds = new Set(selected.map((contact) => contact.user_id));
	const available = contacts?.filter((contact) => !participantIds.has(contact.user_id));

	return (
		<fieldset className='space-y-2'>
			<legend className='text-sm font-medium dark:text-gray-300'>Поделиться с</legend>
			{loadError ? (
				<div className='flex flex-wrap items-center gap-3'>
					<p className='text-sm text-red-500' role='alert'>{loadError}</p>
					<Button
						type='button'
						variant='outline'
						size='sm'
						disabled={disabled}
						onClick={() => {
							setLoadError('');
							setLoadAttempt((attempt) => attempt + 1);
						}}
					>
						Повторить
					</Button>
				</div>
			) : !available ? (
				<p className='text-sm text-gray-500 dark:text-gray-400' role='status'>Загружаем контакты…</p>
			) : available.length === 0 ? (
				<p className='text-sm text-gray-500 dark:text-gray-400'>
					{participants?.length
						? 'У всех доступных контактов уже есть доступ.'
						: 'Поделиться можно с людьми, с которыми у вас было занятие.'}
				</p>
			) : (
				<ul className='max-h-52 overflow-y-auto divide-y rounded-md border dark:border-gray-700'>
					{available.map((contact) => {
						const id = `${pickerId}-${contact.user_id}`;
						return (
							<li key={contact.user_id} className='flex items-center gap-3 px-3 py-2'>
								<Checkbox
									id={id}
									type='button'
									checked={selectedIds.has(contact.user_id)}
									disabled={disabled}
									onCheckedChange={(checked) => {
										onChange(checked === true
											? [...selected, contact]
											: selected.filter((person) => person.user_id !== contact.user_id));
									}}
								/>
								<Label htmlFor={id} className='min-w-0 flex-1 flex-wrap cursor-pointer'>
									<span className='break-words'>{contactName(contact)}</span>
									<span className='text-xs font-normal text-gray-500 dark:text-gray-400'>
										Последнее занятие: {formatAppointmentDate(contact.last_appointment_at)}
									</span>
								</Label>
							</li>
						);
					})}
				</ul>
			)}
		</fieldset>
	);
}

export function LessonSharing({
	token,
	lessonId,
	initialFailures,
}: {
	token: string;
	lessonId: string;
	initialFailures: SharingFailure[];
}) {
	const [participants, setParticipants] = useState<Participant[] | null>(null);
	const [selected, setSelected] = useState<Contact[]>(() => initialFailures.map(({ contact }) => contact));
	const [failures, setFailures] = useState(initialFailures);
	const [loadAttempt, setLoadAttempt] = useState(0);
	const [loadError, setLoadError] = useState('');
	const [actionError, setActionError] = useState('');
	const [saving, setSaving] = useState(false);

	useEffect(() => {
		let cancelled = false;
		listParticipants(token, lessonId).then(
			(items) => {
				if (cancelled) return;
				const ids = new Set(items.map((person) => person.user_id));
				setParticipants(items);
				setFailures((previous) => previous.filter(({ contact }) => !ids.has(contact.user_id)));
				setSelected((previous) => previous.filter((contact) => !ids.has(contact.user_id)));
			},
			(error) => {
				if (!cancelled) setLoadError(error.message || 'Не удалось загрузить участников');
			},
		);
		return () => {
			cancelled = true;
		};
	}, [token, lessonId, loadAttempt]);

	const addSelected = async () => {
		setSaving(true);
		setActionError('');
		try {
			const result = await shareWithContacts(token, lessonId, selected);
			if (result.participants) setParticipants(result.participants);
			const attemptedIds = new Set(selected.map((contact) => contact.user_id));
			const grantedIds = new Set(result.participants?.map((person) => person.user_id));
			setFailures((previous) => [
				...previous.filter(({ contact }) => !attemptedIds.has(contact.user_id)),
				...result.failures,
			].filter(({ contact }) => !grantedIds.has(contact.user_id)));
			setSelected(result.failures
				.filter(({ contact }) => !grantedIds.has(contact.user_id))
				.map(({ contact }) => contact));
		} finally {
			setSaving(false);
		}
	};

	const revokeAccess = async (person: Participant) => {
		setSaving(true);
		setActionError('');
		try {
			await removeParticipant(token, lessonId, person.user_id);
			setParticipants((previous) => previous?.filter((item) => item.user_id !== person.user_id) ?? []);
		} catch (error) {
			setActionError(error instanceof Error ? error.message : 'Не удалось убрать участника');
		} finally {
			setSaving(false);
		}
	};

	return (
		<Dialog>
			<div className='space-y-2'>
				<DialogTrigger className={buttonVariants({ variant: 'outline', size: 'sm' })}>
					<Share2 aria-hidden='true' />
					Поделиться
				</DialogTrigger>
				{failures.length > 0 && (
					<p className='text-sm text-amber-800 dark:text-amber-300' role='alert'>
						Не удалось выдать доступ всем выбранным получателям. Откройте «Поделиться», чтобы повторить попытку.
					</p>
				)}
			</div>
			<DialogContent className='max-h-[calc(100dvh-2rem)] grid-rows-[auto_minmax(0,1fr)] gap-3 p-4 sm:p-6 dark:border-gray-700 dark:bg-gray-800'>
				<DialogHeader className='pr-7 text-left'>
					<DialogTitle>Доступ к записи</DialogTitle>
					<DialogDescription>Выберите, кто может открыть запись и её материалы.</DialogDescription>
				</DialogHeader>
				<div className='min-h-0 space-y-4 overflow-y-auto p-1'>
					{failures.length > 0 && (
						<div className='rounded-md bg-amber-50 p-3 text-sm text-amber-800 dark:bg-amber-900/20 dark:text-amber-300' role='alert'>
							<p>Не удалось выдать доступ:</p>
							<ul className='list-disc pl-5'>
								{failures.map(({ contact, message }) => (
									<li key={contact.user_id}>{contactName(contact)}: {message}</li>
								))}
							</ul>
						</div>
					)}
					{loadError ? (
						<div className='flex flex-wrap items-center gap-3'>
							<p className='text-sm text-red-500' role='alert'>{loadError}</p>
							<Button type='button' variant='outline' size='sm' onClick={() => {
								setLoadError('');
								setLoadAttempt((attempt) => attempt + 1);
							}}>
								Повторить
							</Button>
						</div>
					) : participants === null ? (
						<p className='text-sm text-gray-500 dark:text-gray-400' role='status'>Загружаем участников…</p>
					) : (
						<>
							{participants.length === 0 ? (
								<p className='text-sm text-gray-500 dark:text-gray-400'>Пока доступ есть только у вас.</p>
							) : (
								<ul className='divide-y rounded-md border px-3 dark:border-gray-700'>
									{participants.map((person) => (
										<li key={person.user_id} className='flex flex-wrap items-center justify-between gap-2 py-2 text-sm'>
											<span className='min-w-0 wrap-break-word'>{contactName(person)}</span>
											<Button
												type='button'
												variant='outline'
												size='sm'
												aria-label={`Убрать доступ: ${contactName(person)}`}
												disabled={saving}
												onClick={() => revokeAccess(person)}
											>
												Убрать доступ
											</Button>
										</li>
									))}
								</ul>
							)}
							<LessonContactPicker
								token={token}
								selected={selected}
								onChange={setSelected}
								disabled={saving}
								participants={participants}
							/>
							{actionError && <p className='text-sm text-red-500' role='alert'>{actionError}</p>}
							<Button type='button' size='sm' disabled={saving || selected.length === 0} onClick={addSelected}>
								Выдать доступ
							</Button>
						</>
					)}
				</div>
			</DialogContent>
		</Dialog>
	);
}

export function LeaveSharedLesson({
	token,
	lessonId,
	userId,
	onLeave,
}: {
	token: string;
	lessonId: string;
	userId: number;
	onLeave: () => void;
}) {
	const [removing, setRemoving] = useState(false);
	const [error, setError] = useState('');
	const mounted = useRef(false);

	useEffect(() => {
		mounted.current = true;
		return () => {
			mounted.current = false;
		};
	}, []);

	const leave = async () => {
		setRemoving(true);
		setError('');
		try {
			await removeParticipant(token, lessonId, userId);
			if (mounted.current) onLeave();
		} catch (error) {
			setError(error instanceof Error ? error.message : 'Не удалось убрать запись');
		} finally {
			setRemoving(false);
		}
	};

	return (
		<div className='space-y-2'>
			<Button type='button' variant='outline' size='sm' disabled={removing} onClick={leave}>
				Убрать из «Присланных мне»
			</Button>
			{error && <p className='text-sm text-red-500' role='alert'>{error}</p>}
		</div>
	);
}
