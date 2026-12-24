import type React from "react";
import {
	Alert,
	AlertDescription,
	AlertIcon,
	Box,
	Button,
	Container,
	Flex,
	Grid,
	GridItem,
	Text,
	HStack,
	Icon,
	useColorModeValue,
	useToast,
} from "@chakra-ui/react";
import { useNavigate } from "@tanstack/react-router";
import { FiCheck, FiClock, FiList, FiLogOut } from "react-icons/fi";
import { TodoList, AddTodoForm } from "../features/todo/components";
import {
	useTodos,
	useAddTodo,
	useToggleTodo,
	useDeleteTodo,
} from "../features/todo/hooks";
import { useCurrentUser, useLogout } from "../hooks/useAuth";
import { getErrorMessage } from "../utils/api";

const TodoPage = (): React.ReactElement => {
	const todosQuery = useTodos();
	const addTodoMutation = useAddTodo();
	const toggleTodoMutation = useToggleTodo();
	const deleteTodoMutation = useDeleteTodo();
	const currentUser = useCurrentUser();
	const logout = useLogout();
	const navigate = useNavigate();
	const toast = useToast();

	const todos = todosQuery.data?.items ?? [];
	const isBusy = toggleTodoMutation.isPending || deleteTodoMutation.isPending;

	const showError = (error: Error): void => {
		toast({ status: "error", title: getErrorMessage(error), isClosable: true });
	};

	const handleAddTodo = (title: string): void => {
		addTodoMutation.mutate(title, {
			onSuccess: () => toast({ status: "success", title: "Task added" }),
			onError: showError,
		});
	};

	const handleToggleTodo = (todo: (typeof todos)[number]): void => {
		toggleTodoMutation.mutate(todo, { onError: showError });
	};

	const handleDeleteTodo = (id: number): void => {
		deleteTodoMutation.mutate(id, {
			onSuccess: () => toast({ status: "success", title: "Task deleted" }),
			onError: showError,
		});
	};

	const handleLogout = (): void => {
		logout.mutate(undefined, {
			onSuccess: () => void navigate({ to: "/login" }),
			onError: showError,
		});
	};

	const bgGradient = useColorModeValue(
		"linear(to-br, purple.50, blue.50)",
		"linear(to-br, gray.900, gray.800)"
	);
	const cardBg = useColorModeValue("white", "gray.800");
	const textColor = useColorModeValue("gray.900", "white");

	return (
		<Box
			bgGradient={bgGradient}
			minH="100vh"
			overflow="hidden"
			position="relative"
		>
			{/* Background decoration */}
			<Box inset={0} overflow="hidden" pointerEvents="none" position="absolute">
				<Box
					bgGradient="linear(to-br, purple.200, blue.200)"
					borderRadius="full"
					filter="blur(3xl)"
					h="320px"
					opacity={0.2}
					position="absolute"
					right="-160px"
					top="-160px"
					w="320px"
				/>
				<Box
					bgGradient="linear(to-tr, blue.200, purple.200)"
					borderRadius="full"
					bottom="-160px"
					filter="blur(3xl)"
					h="320px"
					left="-160px"
					opacity={0.2}
					position="absolute"
					w="320px"
				/>
			</Box>

			<Container maxW="6xl" position="relative" px={4} py={12}>
				<Flex align="center" gap={4} justify="flex-end" mb={8}>
					<Text color="gray.600">Signed in as {currentUser.data?.email}</Text>
					<Button
						isLoading={logout.isPending}
						leftIcon={<FiLogOut />}
						variant="outline"
						onClick={handleLogout}
					>
						Log out
					</Button>
				</Flex>

				{/* Stats Cards */}
				<Grid
					gap={6}
					mb={12}
					templateColumns={{ base: "1fr", md: "repeat(3, 1fr)" }}
				>
					<GridItem>
						<Box
							bg={cardBg}
							border="1px"
							borderColor={useColorModeValue("gray.200", "gray.700")}
							borderRadius="2xl"
							p={6}
							shadow="xl"
						>
							<HStack>
								<Box
									alignItems="center"
									bgGradient="linear(to-br, blue.500, blue.600)"
									borderRadius="xl"
									display="flex"
									h={12}
									justifyContent="center"
									w={12}
								>
									<Icon as={FiList} boxSize={6} color="white" />
								</Box>
								<Box>
									<Text color="gray.600" fontSize="sm" fontWeight="medium">
										Total Tasks
									</Text>
									<Text color={textColor} fontSize="2xl" fontWeight="bold">
										{todosQuery.data?.total ?? 0}
									</Text>
								</Box>
							</HStack>
						</Box>
					</GridItem>

					<GridItem>
						<Box
							bg={cardBg}
							border="1px"
							borderColor={useColorModeValue("gray.200", "gray.700")}
							borderRadius="2xl"
							p={6}
							shadow="xl"
						>
							<HStack>
								<Box
									alignItems="center"
									bgGradient="linear(to-br, orange.500, yellow.500)"
									borderRadius="xl"
									display="flex"
									h={12}
									justifyContent="center"
									w={12}
								>
									<Icon as={FiClock} boxSize={6} color="white" />
								</Box>
								<Box>
									<Text color="gray.600" fontSize="sm" fontWeight="medium">
										Active
									</Text>
									<Text color={textColor} fontSize="2xl" fontWeight="bold">
										{todos.filter((todo) => !todo.completed).length}
									</Text>
								</Box>
							</HStack>
						</Box>
					</GridItem>

					<GridItem>
						<Box
							bg={cardBg}
							border="1px"
							borderColor={useColorModeValue("gray.200", "gray.700")}
							borderRadius="2xl"
							p={6}
							shadow="xl"
						>
							<HStack>
								<Box
									alignItems="center"
									bgGradient="linear(to-br, green.500, emerald.500)"
									borderRadius="xl"
									display="flex"
									h={12}
									justifyContent="center"
									w={12}
								>
									<Icon as={FiCheck} boxSize={6} color="white" />
								</Box>
								<Box>
									<Text color="gray.600" fontSize="sm" fontWeight="medium">
										Completed
									</Text>
									<Text color={textColor} fontSize="2xl" fontWeight="bold">
										{todos.filter((todo) => todo.completed).length}
									</Text>
								</Box>
							</HStack>
						</Box>
					</GridItem>
				</Grid>

				<AddTodoForm
					loading={addTodoMutation.isPending}
					onAdd={handleAddTodo}
				/>

				{todosQuery.isError ? (
					<Alert borderRadius="xl" status="error">
						<AlertIcon />
						<AlertDescription flex={1}>
							{getErrorMessage(todosQuery.error)}
						</AlertDescription>
						<Button size="sm" onClick={() => void todosQuery.refetch()}>
							Retry
						</Button>
					</Alert>
				) : null}

				<TodoList
					isBusy={isBusy}
					loading={todosQuery.isLoading}
					todos={todos}
					onDelete={handleDeleteTodo}
					onToggle={handleToggleTodo}
				/>
			</Container>
		</Box>
	);
};

export default TodoPage;
