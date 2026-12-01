import React, { useState } from "react";
import { View, Text, Pressable, Platform, Linking } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { useRouter } from "expo-router";
import { KeyboardAwareScrollView } from "react-native-keyboard-controller";
import Icon from "@react-native-vector-icons/feather";

import { useAuth } from "@/src/auth";
import { Button } from "@/src/Button";
import { Input } from "@/src/Input";
import { ToastHost, toast } from "@/src/Toast";
import { usePlan } from "@/src/plans";
import { APPLE_SUBSCRIPTIONS_URL } from "@/src/legal";
import { colors, spacing, radius, themedStyles, useTheme } from "@/src/theme";

const DELETED = [
  "Your profile, email and trading-profile answers",
  "Watchlist, alerts and alert history",
  "Saved strategies and trade history",
  "Ask AI chats, lesson progress and saved screens",
  "Sign-in on every device",
];

export default function DeleteAccount() {
  useTheme();
  const insets = useSafeAreaInsets();
  const router = useRouter();
  const { user, deleteAccount } = useAuth();
  const plan = usePlan();
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const ready = text.trim().toUpperCase() === "DELETE";

  const onDelete = async () => {
    if (!ready) return;
    setBusy(true);
    try { await deleteAccount(); } // signed out -> the app returns to the sign-in screen
    catch (e: any) { toast(e.message || "Couldn't delete your account", "error"); setBusy(false); }
  };

  return (
    <View style={{ flex: 1, backgroundColor: colors.surface }}>
      <View style={[styles.header, { paddingTop: insets.top + spacing.md }]}>
        <Pressable testID="delete-back" onPress={() => (router.canGoBack() ? router.back() : router.replace("/profile"))} style={styles.back} accessibilityLabel="Back">
          <Icon name="arrow-left" size={20} color={colors.onSurface} />
        </Pressable>
        <Text style={styles.title}>Delete account</Text>
      </View>
      <KeyboardAwareScrollView bottomOffset={24} keyboardShouldPersistTaps="handled" contentContainerStyle={[styles.scroll, { paddingBottom: insets.bottom + spacing["2xl"] }]}>
        <View style={styles.warnBadge}><Icon name="alert-triangle" size={26} color={colors.error} /></View>
        <Text style={styles.lead}>
          This permanently deletes your TraduSI account{user?.email ? ` (${user.email})` : ""}. It can&apos;t be undone.
        </Text>

        <Text style={styles.section}>What gets deleted</Text>
        <View style={styles.card}>
          {DELETED.map((d) => (
            <View key={d} style={styles.row}>
              <Icon name="trash-2" size={14} color={colors.error} />
              <Text style={styles.rowText}>{d}</Text>
            </View>
          ))}
        </View>

        <Text style={styles.section}>Subscriptions</Text>
        <View style={styles.card}>
          {Platform.OS !== "ios" && plan.source === "stripe" ? <Text style={[styles.rowText, { marginBottom: spacing.sm }]}>Your card subscription is cancelled automatically.</Text> : null}
          <Text style={styles.rowText}>
            {plan.source === "app_store" ? "You subscribe through the App Store. " : ""}
            Deleting your account doesn&apos;t cancel an App Store subscription. Cancel it in your Apple ID settings so you&apos;re not charged again.
          </Text>
          {Platform.OS === "ios" ? (
            <Button testID="delete-manage-subs" label="Manage App Store subscriptions" variant="ghost" style={{ marginTop: spacing.md }}
              onPress={() => Linking.openURL(APPLE_SUBSCRIPTIONS_URL).catch(() => {})} />
          ) : null}
          <Text style={[styles.hint, { marginTop: spacing.sm }]}>Payment receipts are kept only as long as tax law requires.</Text>
        </View>

        <Text style={styles.section}>Confirm</Text>
        <Input testID="delete-confirm-input" label="Type DELETE to confirm" value={text} onChangeText={setText} placeholder="DELETE" autoCapitalize="characters" />
        <Button testID="delete-confirm" label="Delete my account permanently" onPress={onDelete} loading={busy} disabled={!ready}
          style={{ backgroundColor: colors.error, borderColor: colors.error }} />
        <Button testID="delete-cancel" label="Keep my account" variant="ghost" onPress={() => router.back()} style={{ marginTop: spacing.sm }} />
      </KeyboardAwareScrollView>
      <ToastHost />
    </View>
  );
}

const styles = themedStyles((colors) => ({
  header: { flexDirection: "row", alignItems: "center", gap: spacing.md, paddingHorizontal: spacing.lg, paddingBottom: spacing.md, borderBottomWidth: 1, borderBottomColor: colors.divider },
  back: { width: 44, height: 44, borderRadius: 22, backgroundColor: colors.surfaceTertiary, alignItems: "center", justifyContent: "center" },
  title: { fontSize: 20, fontWeight: "800", color: colors.onSurface },
  scroll: { padding: spacing.lg },
  warnBadge: { alignSelf: "center", width: 56, height: 56, borderRadius: 28, backgroundColor: colors.surfaceTertiary, alignItems: "center", justifyContent: "center", marginTop: spacing.md },
  lead: { fontSize: 15, color: colors.onSurface, textAlign: "center", lineHeight: 22, marginTop: spacing.md, fontWeight: "600" },
  section: { fontSize: 12, color: colors.muted, fontWeight: "700", textTransform: "uppercase", letterSpacing: 1, marginTop: spacing.xl, marginBottom: spacing.sm },
  card: { backgroundColor: colors.surfaceSecondary, borderRadius: radius.lg, borderWidth: 1, borderColor: colors.border, padding: spacing.lg },
  row: { flexDirection: "row", alignItems: "center", gap: spacing.md, paddingVertical: 6 },
  rowText: { flex: 1, fontSize: 14, color: colors.onSurface, lineHeight: 20 },
  hint: { fontSize: 12, color: colors.muted, lineHeight: 17 },
}));
