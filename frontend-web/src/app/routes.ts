import { createBrowserRouter } from 'react-router';
import Layout from './components/Layout';
import Dashboard from './components/Dashboard';
import Clients from './components/Clients';
import ClientDetails from './components/ClientDetails';
import Sessions from './components/Sessions';
import WorkingHours from './components/WorkingHours';
import Chats from './components/Chats';
import NotFound from './components/NotFound';
import Auth from './components/Auth';
import ProtectedRoute from './components/ProtectedRoute';
import Profile from './components/Profile';
import Specialists from './components/Specialists';
import Favorites from './components/Favorites';
import Lessons from './components/Lessons';
import AIChats from './components/AIChats';
import { SpecialistRoute, ClientRoute } from './components/RoleRoute';
import RouteError from './components/RouteError';

export const router = createBrowserRouter([
	{
		path: '/',
		Component: ProtectedRoute,
		ErrorBoundary: RouteError,
		children: [
			{
				Component: Layout,
				children: [
					{
						Component: SpecialistRoute,
						children: [
							{ index: true, Component: Dashboard },
							{ path: 'clients', Component: Clients },
							{ path: 'clients/:id', Component: ClientDetails },
							{ path: 'working-hours', Component: WorkingHours },
						],
					},
					{
						Component: ClientRoute,
						children: [
							{ path: 'specialists', Component: Specialists },
							{ path: 'favorites', Component: Favorites },
						],
					},
					{ path: 'sessions', Component: Sessions },
					{ path: 'chats', Component: Chats },
					{ path: 'lessons', Component: Lessons },
				{ path: 'ai-assistant', Component: AIChats },
				{ path: 'ai-assistant/:chatId', Component: AIChats },
					{ path: 'profile', Component: Profile },
					{ path: '*', Component: NotFound },
				],
			},
		],
	},
	{
		path: '/auth',
		Component: Auth,
		ErrorBoundary: RouteError,
	},
]);
