// Mirrors the backend's TodoResponse and PaginatedResponse schemas.
export interface Todo {
	id: number;
	title: string;
	completed: boolean;
	created_at: string;
	updated_at: string;
}

export interface TodoPage {
	items: Array<Todo>;
	total: number;
	page: number;
	size: number;
	pages: number;
}
