import { StyleSheet, Text, View } from 'react-native';

export const HOME_TEXT = {
  title: 'LungGuard AI',
  status: 'Research prototype. Not for clinical use.',
} as const;

export function HomeScreen() {
  return (
    <View style={styles.container}>
      <Text accessibilityRole="header" style={styles.title}>
        {HOME_TEXT.title}
      </Text>
      <Text style={styles.status}>{HOME_TEXT.status}</Text>
    </View>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, alignItems: 'center', justifyContent: 'center', padding: 24 },
  title: { fontSize: 28, fontWeight: '700' },
  status: { fontSize: 16, marginTop: 12, textAlign: 'center' },
});
