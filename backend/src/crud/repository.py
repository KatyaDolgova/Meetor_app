from sqlalchemy.ext.asyncio import AsyncSession

from src.crud.impl import (
    AppointmentAttendeeDAO,
    AppointmentDAO,
    AvailabilitySlotsDAO,
    CategoryDAO,
    ChatMembersDAO,
    ChatMessagesDAO,
    ChatsDAO,
    ClientDAO,
    ClientNoteDAO,
    FavoritesDAO,
    LessonDAO,
    LessonMaterialDAO,
    LessonMaterialHideDAO,
    LessonParticipantDAO,
    LessonTranscriptDAO,
    PaymentMethodDAO,
    ServiceDAO,
    SpecialistDAO,
    UserDAO,
    WorkingHoursDAO,
)
from src.crud.impl.admin import AdminDAO
from src.crud.impl.ai_chat import AIChatDAO


class Store:
    """Центральное хранилище данных для доступа к DAO объектам.

    Предоставляет единую точку доступа к различным DAO объектам через
    свойства. Использует ленивую инициализацию для создания DAO только
    при первом обращении. Интегрируется с сервисным слоем для выполнения
    бизнес-логики и операций с базой данных.

    Используется в:
    - Сервисном слое (ServiceImpl) для доступа к данным
    - Middleware для управления транзакциями
    - Эндпоинтах через dependency injection
    """

    def __init__(
        self,
        session: AsyncSession,
    ):
        """Инициализирует хранилище данных с асинхронной сессией.

        Args:
            session (AsyncSession): Асинхронная сессия SQLAlchemy для
                выполнения операций с базой данных.
        """
        self._session = session
        self._user_dao: UserDAO | None = None
        self._client_dao: ClientDAO | None = None
        self._admin_dao: AdminDAO | None = None
        self._payment_method_dao: PaymentMethodDAO | None = None
        self._favorite_dao: FavoritesDAO | None = None
        self._specialist_dao: SpecialistDAO | None = None
        self._chats_dao: ChatsDAO | None = None
        self._chat_members_dao: ChatMembersDAO | None = None
        self._chat_messages_dao: ChatMessagesDAO | None = None
        self._appointment_dao: AppointmentDAO | None = None
        self._appointment_attendee_dao: AppointmentAttendeeDAO | None = None
        self._client_note_dao: ClientNoteDAO | None = None
        self._working_hours_dao: WorkingHoursDAO | None = None
        self._availability_slot_dao: AvailabilitySlotsDAO | None = None
        self._category_dao: CategoryDAO | None = None
        self._service_dao: ServiceDAO | None = None
        self._lesson_dao: LessonDAO | None = None
        self._lesson_transcript_dao: LessonTranscriptDAO | None = None
        self._lesson_participant_dao: LessonParticipantDAO | None = None
        self._lesson_material_dao: LessonMaterialDAO | None = None
        self._lesson_material_hide_dao: LessonMaterialHideDAO | None = None
        self._ai_chat_dao: AIChatDAO | None = None

    @property
    def ai_chat(self) -> AIChatDAO:
        if self._ai_chat_dao is None:
            self._ai_chat_dao = AIChatDAO(session=self._session)
        return self._ai_chat_dao

    @property
    def session(self) -> AsyncSession:
        """Возвращает сессию SQLAlchemy (для сервисов, делающих flush напрямую)."""
        return self._session

    @property
    def availability_slot(self) -> AvailabilitySlotsDAO:
        """Возвращает интерфейс для работы со слотами доступности."""
        if self._availability_slot_dao is None:
            self._availability_slot_dao = AvailabilitySlotsDAO(session=self._session)
        return self._availability_slot_dao

    @property
    def user(self) -> UserDAO:
        """Возвращает интерфейс для работы с пользователями.

        Returns:
            UserDAO: Интерфейс для работы с пользователями.
        """
        if self._user_dao is None:
            self._user_dao = UserDAO(session=self._session)
        return self._user_dao

    @property
    def client(self) -> ClientDAO:
        """Возвращает интерфейс для работы с клиентами.

        Returns:
            ClientDAO: Интерфейс для работы с клиентами.
        """
        if self._client_dao is None:
            self._client_dao = ClientDAO(session=self._session)
        return self._client_dao

    @property
    def admin(self) -> AdminDAO:
        """Возвращает интерфейс для работы с админами.

        Returns:
            AdminDAO: Интерфейс для работы с админами.
        """
        if self._admin_dao is None:
            self._admin_dao = AdminDAO(session=self._session)
        return self._admin_dao

    @property
    def payment_method(self) -> PaymentMethodDAO:
        """Возвращает интерфейс для работы с методами оплаты клиентов.

        Returns:
            ClientDAO: Интерфейс для работы с методами оплаты клиентов.
        """
        if self._payment_method_dao is None:
            self._payment_method_dao = PaymentMethodDAO(session=self._session)
        return self._payment_method_dao

    @property
    def favorite(self) -> FavoritesDAO:
        """Возвращает интерфейс для работы с избранными специалистами клиента.

        Returns:
            FavoritesDAO: Интерфейс для работы с избранными специалистами клиента.
        """
        if self._favorite_dao is None:
            self._favorite_dao = FavoritesDAO(session=self._session)
        return self._favorite_dao

    @property
    def specialist(self) -> SpecialistDAO:
        """Возвращает интерфейс для работы с специалистами

        Returns:
            SpecialistDAO: Интерфейс для работы с специалистами
        """
        if self._specialist_dao is None:
            self._specialist_dao = SpecialistDAO(session=self._session)
        return self._specialist_dao

    @property
    def chat(self) -> ChatsDAO:
        """Возвращает интерфейс для работы с чатами

        Returns:
            GroupsDAO: Интерфейс для работы с чатами
        """
        if self._chats_dao is None:
            self._chats_dao = ChatsDAO(session=self._session)
        return self._chats_dao

    @property
    def chat_member(self) -> ChatMembersDAO:
        """Возвращает интерфейс для работы с участниками чатами

        Returns:
            ChatMembersDAO: Интерфейс для работы с участниками чатами
        """
        if self._chat_members_dao is None:
            self._chat_members_dao = ChatMembersDAO(session=self._session)
        return self._chat_members_dao

    @property
    def chat_message(self) -> ChatMessagesDAO:
        """Возвращает интерфейс для работы с сообщениями чатами

        Returns:
            ChatMessagesDAO: Интерфейс для работы с сообщениями чатами
        """
        if self._chat_messages_dao is None:
            self._chat_messages_dao = ChatMessagesDAO(session=self._session)
        return self._chat_messages_dao

    @property
    def appointment(self) -> AppointmentDAO:
        """Возвращает интерфейс для работы со встречами

        Returns:
            AppointmentDAO: Интерфейс для работы с участниками встречи
        """
        if self._appointment_dao is None:
            self._appointment_dao = AppointmentDAO(session=self._session)
        return self._appointment_dao

    @property
    def appointment_attendee(self) -> AppointmentAttendeeDAO:
        """Возвращает интерфейс для работы с сообщениями чатами

        Returns:
            AppointmentAttendeeDAO: Интерфейс для работы с сообщениями чатами
        """
        if self._appointment_attendee_dao is None:
            self._appointment_attendee_dao = AppointmentAttendeeDAO(
                session=self._session
            )
        return self._appointment_attendee_dao

    @property
    def client_note(self) -> ClientNoteDAO:
        if self._client_note_dao is None:
            self._client_note_dao = ClientNoteDAO(session=self._session)
        return self._client_note_dao

    @property
    def working_hours(self) -> WorkingHoursDAO:
        if self._working_hours_dao is None:
            self._working_hours_dao = WorkingHoursDAO(session=self._session)
        return self._working_hours_dao

    @property
    def lesson(self) -> LessonDAO:
        """Возвращает интерфейс для работы с уроками."""
        if self._lesson_dao is None:
            self._lesson_dao = LessonDAO(session=self._session)
        return self._lesson_dao

    @property
    def lesson_transcript(self) -> LessonTranscriptDAO:
        """Возвращает интерфейс для работы с транскриптами уроков."""
        if self._lesson_transcript_dao is None:
            self._lesson_transcript_dao = LessonTranscriptDAO(session=self._session)
        return self._lesson_transcript_dao

    @property
    def lesson_participant(self) -> LessonParticipantDAO:
        """Возвращает интерфейс для работы с участниками уроков."""
        if self._lesson_participant_dao is None:
            self._lesson_participant_dao = LessonParticipantDAO(session=self._session)
        return self._lesson_participant_dao

    @property
    def lesson_material(self) -> LessonMaterialDAO:
        """Возвращает интерфейс для работы с материалами уроков."""
        if self._lesson_material_dao is None:
            self._lesson_material_dao = LessonMaterialDAO(session=self._session)
        return self._lesson_material_dao

    @property
    def lesson_material_hide(self) -> LessonMaterialHideDAO:
        """Возвращает интерфейс для работы с личным скрытием материалов."""
        if self._lesson_material_hide_dao is None:
            self._lesson_material_hide_dao = LessonMaterialHideDAO(
                session=self._session
            )
        return self._lesson_material_hide_dao

    @property
    def category(self) -> CategoryDAO:
        """Возвращает интерфейс для работы со справочником категорий."""
        if self._category_dao is None:
            self._category_dao = CategoryDAO(session=self._session)
        return self._category_dao

    @property
    def service(self) -> ServiceDAO:
        """Возвращает интерфейс для работы с услугами специалистов."""
        if self._service_dao is None:
            self._service_dao = ServiceDAO(session=self._session)
        return self._service_dao
