import React, { useState } from "react";
import { View, Text, Pressable, Modal, ScrollView } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import Icon from "@react-native-vector-icons/feather";

import { api } from "./api";
import { useAuth } from "./auth";
import { Button } from "./Button";
import { toast } from "./Toast";
import { PRIVACY_URL, openLink } from "./legal";
import { colors, spacing, radius, themedStyles, useTheme } from "./theme";

const SENT: [string, string, string][] = [
  ["message-circle", "What you type or say", "Your Ask AI questions and recent chat messages, and voice recordings while you hold the microphone."],
  ["user", "Your trading details", "Your trading-profile answers (experience, risk tolerance, account size and type, options level) and, in Ask AI, your saved strategies with their profit and loss."],
  ["trending-up", "Market data", "The tickers you look at and TraduSI's numbers for them: prices, scores and trade plans."],
];

/** Apple 5.1.2(i): say what is sent, who receives it, and get permission before any AI request. */
export function useAIConsent() {
  const { user, refresh } = useAuth();
  const granted = !!user?.ai_consent?.granted;
  const setConsent = async (g: boolean) => {
    await api("/api/user/ai-consent", { method: "POST", body: JSON.stringify({ granted: g }) });
    await refresh();
  };
  return { granted, setConsent };
}

type Actions = { onAllow: () => void; onDecline: () => void; busy?: boolean };

export function AIConsentCard(p: Actions) {
  return (
    <>
      <AIConsentBody />
      <AIConsentActions {...p} />
    </>
  );
}

function AIConsentActions({ onAllow, onDecline, busy }: Actions) {
  return (
    <View style={s.actions}>
      <Button testID="ai-consent-allow" label="Allow AI features" onPress={onAllow} loading={busy} />
      <Button testID="ai-consent-decline" label="Not now" variant="ghost" onPress={onDecline} style={{ marginTop: spacing.sm }} />
    </View>
  );
}

function AIConsentBody() {
  useTheme();
  return (
    <View testID="ai-consent-card" style={s.card}>
      <View style={s.badge}><Icon name="zap" size={24} color={colors.brandPrimary} /></View>
      <Text style={s.title}>Allow AI features?</Text>
      <Text style={s.lead}>Ask AI, AI explanations, the AI stock thesis and voice send data to outside AI services. Nothing is sent until you allow it.</Text>

      <Text style={s.section}>What is sent</Text>
      {SENT.map(([icon, head, body]) => (
        <View key={head} style={s.row}>
          <Icon name={icon as any} size={16} color={colors.brandPrimary} style={{ marginTop: 2 }} />
          <View style={{ flex: 1 }}>
            <Text style={s.rowHead}>{head}</Text>
            <Text style={s.rowBody}>{body}</Text>
          </View>
        </View>
      ))}

      <Text style={s.section}>Who receives it</Text>
      <Text style={s.rowBody}>
        <Text style={s.strong}>Anthropic</Text> (Claude AI models) writes answers, explanations and stock theses.{" "}
        <Text style={s.strong}>ElevenLabs</Text> turns your voice into text and reads answers aloud. Requests pass through{" "}
        <Text style={s.strong}>Emergent Labs</Text>, our AI and hosting provider.
      </Text>

      <Text style={s.section}>Never sent</Text>
      <Text style={s.rowBody}>Your name, email address, password or payment details. We don&apos;t sell your data or use it for advertising.</Text>
      <Text style={[s.rowBody, { marginTop: spacing.sm }]}>You can turn AI features off any time in Profile &gt; AI features.</Text>

      <Pressable testID="ai-consent-privacy" onPress={() => openLink(PRIVACY_URL)} style={s.link} accessibilityRole="link">
        <Text style={s.linkText}>Read the Privacy Policy</Text>
      </Pressable>
    </View>
  );
}

/** Wrap any AI action: runs it right away when allowed, otherwise asks first (render `modal`). */
export function useAIGate() {
  useTheme();
  const insets = useSafeAreaInsets();
  const { granted, setConsent } = useAIConsent();
  const [pending, setPending] = useState<{ fn: () => void } | null>(null);
  const [busy, setBusy] = useState(false);
  const run = (fn: () => void) => (granted ? fn() : setPending({ fn }));
  const allow = async () => {
    setBusy(true);
    try {
      await setConsent(true);
      const p = pending;
      setPending(null);
      p?.fn();
    } catch (e: any) { toast(e.message || "Couldn't save your choice", "error"); }
    finally { setBusy(false); }
  };
  const modal = (
    <Modal visible={!!pending} transparent animationType="slide" onRequestClose={() => setPending(null)}>
      <View style={s.wrap}>
        <View style={[s.sheet, { paddingBottom: insets.bottom + spacing.lg }]}>
          <ScrollView showsVerticalScrollIndicator={false} style={{ flexShrink: 1 }}>
            <AIConsentBody />
          </ScrollView>
          {/* buttons stay visible below the scrolling details */}
          <AIConsentActions onAllow={allow} onDecline={() => setPending(null)} busy={busy} />
        </View>
      </View>
    </Modal>
  );
  return { granted, run, modal, setConsent };
}

export function AIOffNote({ text, onPress, testID = "ai-off-note" }: { text: string; onPress: () => void; testID?: string }) {
  useTheme();
  return (
    <Pressable testID={testID} onPress={onPress} style={s.note}>
      <Icon name="zap-off" size={16} color={colors.brandPrimary} />
      <Text style={s.noteText}>{text}</Text>
      <Text style={s.linkText}>Turn on</Text>
    </Pressable>
  );
}

const s = themedStyles((colors) => ({
  card: { paddingVertical: spacing.md },
  actions: { paddingTop: spacing.sm },
  badge: { alignSelf: "center", width: 56, height: 56, borderRadius: 28, backgroundColor: colors.brandSecondary, alignItems: "center", justifyContent: "center" },
  title: { fontSize: 22, fontWeight: "800", color: colors.onSurface, textAlign: "center", marginTop: spacing.md },
  lead: { fontSize: 14, color: colors.onSurfaceSecondary, textAlign: "center", lineHeight: 20, marginTop: spacing.sm },
  section: { fontSize: 11, fontWeight: "800", color: colors.muted, textTransform: "uppercase", letterSpacing: 1, marginTop: spacing.lg, marginBottom: spacing.sm },
  row: { flexDirection: "row", gap: spacing.md, marginBottom: spacing.md },
  rowHead: { fontSize: 14, fontWeight: "700", color: colors.onSurface },
  rowBody: { fontSize: 13, color: colors.onSurfaceSecondary, lineHeight: 19 },
  strong: { fontWeight: "700", color: colors.onSurface },
  link: { minHeight: 44, alignItems: "center", justifyContent: "center", marginVertical: spacing.sm },
  linkText: { color: colors.brandPrimary, fontWeight: "700", fontSize: 13 },
  wrap: { flex: 1, justifyContent: "flex-end", backgroundColor: colors.backdrop },
  sheet: { maxHeight: "90%", backgroundColor: colors.sheet, borderTopLeftRadius: 24, borderTopRightRadius: 24, paddingHorizontal: spacing.xl, paddingTop: spacing.md },
  note: { flexDirection: "row", alignItems: "center", gap: spacing.sm, minHeight: 48, paddingHorizontal: spacing.md, borderRadius: radius.md, borderWidth: 1, borderStyle: "dashed", borderColor: colors.brandPrimary, backgroundColor: colors.brandSecondary, marginVertical: spacing.sm },
  noteText: { flex: 1, fontSize: 12, color: colors.onBrandSecondary, lineHeight: 17 },
}));
