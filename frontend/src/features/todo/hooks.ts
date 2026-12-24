import {
	useMutation,
	useQuery,
	useQueryClient,
	type UseMutationResult,
	type UseQueryResult,
} from "@tanstack/react-query";
import api, { type ApiResponse } from "../../utils/api";
import type { Todo, TodoPage } from "./types";

export const todoQueryKeys = {
	all: ["todos"] as const,
	list: (page: number, size: number) =>
		[...todoQueryKeys.all, "list", { page, size }] as const,
};

export async function fetchTodos(
	page: number,
	size: number
): Promise<TodoPage> {
	const response = await api.get<ApiResponse<TodoPage>>("/todos/", {
		params: { page, size },
	});
	return response.data.data;
}

export async function addTodo(title: string): Promise<Todo> {
	const response = await api.post<ApiResponse<Todo>>("/todos/", { title });
	return response.data.data;
}

export async function updateTodo(
	id: number,
	changes: Partial<Pick<Todo, "title" | "completed">>
): Promise<Todo> {
	const response = await api.patch<ApiResponse<Todo>>(`/todos/${id}`, changes);
	return response.data.data;
}

export async function deleteTodo(id: number): Promise<void> {
	await api.delete(`/todos/${id}`);
}

export function useTodos(page = 1, size = 100): UseQueryResult<TodoPage> {
	return useQuery({
		queryKey: todoQueryKeys.list(page, size),
		queryFn: () => fetchTodos(page, size),
	});
}

function useTodoMutation<Variables, Result>(
	mutationFn: (variables: Variables) => Promise<Result>
): UseMutationResult<Result, Error, Variables> {
	const queryClient = useQueryClient();
	return useMutation({
		mutationFn,
		onSuccess: () =>
			queryClient.invalidateQueries({ queryKey: todoQueryKeys.all }),
	});
}

export function useAddTodo(): UseMutationResult<Todo, Error, string> {
	return useTodoMutation(addTodo);
}

export function useToggleTodo(): UseMutationResult<Todo, Error, Todo> {
	return useTodoMutation((todo: Todo) =>
		updateTodo(todo.id, { completed: !todo.completed })
	);
}

export function useDeleteTodo(): UseMutationResult<void, Error, number> {
	return useTodoMutation(deleteTodo);
}
