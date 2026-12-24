import {
	Box,
	Button,
	Flex,
	FormControl,
	FormErrorMessage,
	FormLabel,
	Heading,
	Icon,
	Input,
	Spinner,
	useToast,
	VStack,
} from "@chakra-ui/react";
import { useNavigate } from "@tanstack/react-router";
import { useState, type ChangeEvent, type FormEvent } from "react";
import { FiLogIn } from "react-icons/fi";
import { useLogin } from "../hooks/useAuth";
import { getErrorMessage } from "../utils/api";

export function LoginPage(): React.JSX.Element {
	const login = useLogin();
	const toast = useToast();
	const navigate = useNavigate();

	const [email, setEmail] = useState<string>("");
	const [password, setPassword] = useState<string>("");
	const [touchedFields, setTouchedFields] = useState<{
		email: boolean;
		password: boolean;
	}>({
		email: false,
		password: false,
	});

	function handleSubmit(event: FormEvent<HTMLFormElement>): void {
		event.preventDefault();
		setTouchedFields({ email: true, password: true });
		if (!email || !password) return;
		login.mutate(
			{ email, password },
			{
				onSuccess: (user) => {
					toast({
						description: `Welcome, ${user.first_name ?? user.email}!`,
						duration: 2500,
						isClosable: true,
						status: "success",
						title: "Login successful!",
					});
					void navigate({ to: "/todo" });
				},
				onError: (error) => {
					toast({
						description: getErrorMessage(error),
						duration: 5000,
						isClosable: true,
						status: "error",
						title: "Login failed!",
					});
				},
			}
		);
	}

	function handleEmailChange(event: ChangeEvent<HTMLInputElement>): void {
		setEmail(event.target.value);
	}

	function handlePasswordChange(event: ChangeEvent<HTMLInputElement>): void {
		setPassword(event.target.value);
	}

	function handleEmailBlur(): void {
		setTouchedFields((previous) => ({ ...previous, email: true }));
	}

	function handlePasswordBlur(): void {
		setTouchedFields((previous) => ({ ...previous, password: true }));
	}

	return (
		<Flex
			align="center"
			bgGradient="linear(to-br, teal.50, blue.50)"
			justify="center"
			minH="100vh"
		>
			<Box
				bg="white"
				boxShadow="2xl"
				px={{ base: 4, md: 8 }}
				py={{ base: 6, md: 10 }}
				rounded="2xl"
				w={{ base: "96%", sm: "90%", md: "400px" }}
			>
				<VStack align="stretch" spacing={6}>
					<Flex justify="center">
						<Icon
							as={FiLogIn as React.ElementType}
							color="teal.400"
							h={10}
							w={10}
						/>
					</Flex>
					<Heading color="teal.700" mb={2} size="lg" textAlign="center">
						Sign In
					</Heading>
					<form onSubmit={handleSubmit}>
						<VStack align="stretch" spacing={5}>
							<FormControl isInvalid={touchedFields.email && !email}>
								<FormLabel>Email</FormLabel>
								<Input
									autoFocus
									autoComplete="email"
									placeholder="you@example.com"
									size="lg"
									type="email"
									value={email}
									onBlur={handleEmailBlur}
									onChange={handleEmailChange}
								/>
								<FormErrorMessage>Email is required.</FormErrorMessage>
							</FormControl>
							<FormControl isInvalid={touchedFields.password && !password}>
								<FormLabel>Password</FormLabel>
								<Input
									autoComplete="current-password"
									placeholder="Enter your password"
									size="lg"
									type="password"
									value={password}
									onBlur={handlePasswordBlur}
									onChange={handlePasswordChange}
								/>
								<FormErrorMessage>Password is required.</FormErrorMessage>
							</FormControl>
							<Button
								boxShadow="md"
								colorScheme="teal"
								disabled={!email || !password}
								isLoading={login.isPending}
								leftIcon={login.isPending ? <Spinner size="sm" /> : <FiLogIn />}
								loadingText="Signing in..."
								mt={2}
								size="lg"
								type="submit"
							>
								Sign In
							</Button>
						</VStack>
					</form>
				</VStack>
			</Box>
		</Flex>
	);
}
