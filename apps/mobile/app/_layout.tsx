import { Stack } from 'expo-router';

// Routes and navigation only (Master Plan Section 9); screens live in src/features.
export default function RootLayout() {
  return <Stack screenOptions={{ headerShown: false }} />;
}
