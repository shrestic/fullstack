import {
	queryOptions,
	useMutation,
	useQuery,
	useQueryClient,
	type UseMutationResult,
	type UseQueryResult,
} from "@tanstack/react-query";
import api, { type ApiResponse } from "../utils/api";

export interface LoginBody {
	email: string;
	password: string;
}

// Mirrors the backend's UserResponse schema.
export interface CurrentUser {
	id: number;
	email: string;
	first_name: string | null;
	last_name: string | null;
	role: string | null;
	is_active: boolean | null;
}

// The access token is an httpOnly cookie the browser sends itself; nothing is stored here.
export const currentUserQuery = queryOptions({
	queryKey: ["currentUser"],
	queryFn: async (): Promise<CurrentUser> => {
		const response = await api.get<ApiResponse<CurrentUser>>("/users/me");
		return response.data.data;
	},
	retry: false,
	staleTime: 60_000,
});

export function useCurrentUser(): UseQueryResult<CurrentUser> {
	return useQuery(currentUserQuery);
}

export function useLogin(): UseMutationResult<CurrentUser, Error, LoginBody> {
	const queryClient = useQueryClient();
	return useMutation({
		mutationFn: async (body: LoginBody): Promise<CurrentUser> => {
			const response = await api.post<ApiResponse<CurrentUser>>(
				"/auth/login",
				body
			);
			return response.data.data;
		},
		onSuccess: (user: CurrentUser): void => {
			queryClient.setQueryData(currentUserQuery.queryKey, user);
		},
	});
}

export function useLogout(): UseMutationResult<void, Error, void> {
	const queryClient = useQueryClient();
	return useMutation({
		mutationFn: async (): Promise<void> => {
			await api.post("/auth/logout");
		},
		onSuccess: (): void => {
			queryClient.clear();
		},
	});
}
