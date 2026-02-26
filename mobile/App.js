import React, { useState, useRef, useEffect } from "react";
import {
  View,
  Image,
  Text,
  TextInput,
  TouchableOpacity,
  FlatList,
  StyleSheet,
  KeyboardAvoidingView,
  Platform,
  ActivityIndicator,
  ScrollView,
} from "react-native";
import { StatusBar } from "expo-status-bar";
import ChatMessage from "./src/components/ChatMessage";
import JourneyMap from "./src/components/JourneyMap";
import CsvAnalyzer from "./src/components/CsvAnalyzer";
import { findPathFromNaturalLanguage } from "./src/api/sncfApi";

const INITIAL_MESSAGE = {
  id: "0",
  isUser: false,
  text: "Bonjour !\nJe suis l'assistant SNCF. Où allons nous aujourd'hui ?",
  journey: null,
};

export default function App() {
  const [messages, setMessages] = useState([INITIAL_MESSAGE]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [isAtBottom, setIsAtBottom] = useState(true);
  const [csvModalVisible, setCsvModalVisible] = useState(false);
  const flatListRef = useRef(null);

  const SCROLL_BOTTOM_THRESHOLD = 80;

  const handleScroll = (e) => {
    const { contentOffset, contentSize, layoutMeasurement } = e.nativeEvent;
    const atBottom =
      contentOffset.y + layoutMeasurement.height >=
      contentSize.height - SCROLL_BOTTOM_THRESHOLD;
    setIsAtBottom(atBottom);
  };

  const scrollToLastMessage = () => {
    flatListRef.current?.scrollToEnd({ animated: true });
    setIsAtBottom(true);
  };

  useEffect(() => {
    const timer = setTimeout(scrollToLastMessage, 100);
    return () => clearTimeout(timer);
  }, [messages]);

  const sendMessage = async () => {
    const trimmed = input.trim();
    if (!trimmed || loading) return;

    const userMessage = {
      id: Date.now().toString(),
      isUser: true,
      text: trimmed,
      journey: null,
    };
    setMessages((prev) => [...prev, userMessage]);
    setInput("");
    setLoading(true);

    try {
      const result = await findPathFromNaturalLanguage(trimmed);

      if (result.success) {
        const viaText =
          result.via?.length > 0
            ? `\nVia : ${result.via.join(", ")}`
            : "";
        const aiMessage = {
          id: (Date.now() + 1).toString(),
          isUser: false,
          text: `Trajet trouvé : ${result.departure_station} → ${result.arrival_station}${viaText}\nDurée : ${result.total_duration_formatted}\n${result.number_of_stops} gare(s)`,
          journey: {
            path: result.path,
            segments: result.segments,
            totalDuration: result.total_duration_formatted,
            departure: result.departure_station,
            arrival: result.arrival_station,
            journeysOptions: result.journeysOptions || [],
            via: result.via || [],
          },
        };
        setMessages((prev) => [...prev, aiMessage]);
      } else {
        const fallbacks = [
          "Je ne peux vous aider dans cette demande. Cette phrase ne m'aide pas à identifier votre trajet. Veuillez préciser votre gare de départ et d'arrivée.",
          "Cette formulation ne me permet pas de trouver votre trajet. Pouvez-vous préciser départ et arrivée ?",
          "Je n'ai pas saisi votre demande. Pouvez-vous reformuler en indiquant gare de départ et d'arrivée ?",
        ];
        const errorText =
          result.error ||
          fallbacks[Math.floor(Math.random() * fallbacks.length)];
        setMessages((prev) => [
          ...prev,
          {
            id: (Date.now() + 1).toString(),
            isUser: false,
            text: errorText,
            journey: null,
          },
        ]);
      }
    } catch (err) {
      const errMsg =
        err.message ||
        "Erreur inconnue. Vérifiez que le backend tourne avec: uvicorn backend.main:app --reload --host 0.0.0.0";
      setMessages((prev) => [
        ...prev,
        {
          id: (Date.now() + 1).toString(),
          isUser: false,
          text: `Erreur: ${errMsg}\n\nVérifiez aussi l'IP dans mobile/src/config.js (BACKEND_IP).`,
          journey: null,
        },
      ]);
    } finally {
      setLoading(false);
    }
  };

  const renderItem = ({ item }) => (
    <View>
      <ChatMessage
        message={item.text}
        isUser={item.isUser}
        stationNames={
          item.journey?.path?.map((s) => s.station_name).filter(Boolean) ?? null
        }
      />
      {item.journey && (
        <JourneyMap
          path={item.journey.path}
          segments={item.journey.segments}
          totalDuration={item.journey.totalDuration}
          departure={item.journey.departure}
          arrival={item.journey.arrival}
          journeysOptions={item.journey.journeysOptions}
          via={item.journey.via}
        />
      )}
    </View>
  );

  return (
    <View style={styles.container}>
      <StatusBar style="light" backgroundColor="#0c131f" />
      <View style={styles.header}>
        <Image source={require("./assets/sncf.png")} style={styles.logo} />
        <TouchableOpacity
          style={styles.csvButton}
          onPress={() => setCsvModalVisible(true)}
        >
          <Text style={styles.csvButtonText}>📄 CSV</Text>
        </TouchableOpacity>
      </View>

      <CsvAnalyzer
        visible={csvModalVisible}
        onClose={() => setCsvModalVisible(false)}
      />

      <FlatList
        ref={flatListRef}
        data={messages}
        renderItem={renderItem}
        keyExtractor={(item) => item.id}
        contentContainerStyle={styles.listContent}
        onScroll={handleScroll}
        scrollEventThrottle={100}
        onContentSizeChange={scrollToLastMessage}
      />

      {!isAtBottom && (
        <TouchableOpacity
          style={styles.scrollToBottomButton}
          onPress={scrollToLastMessage}
          activeOpacity={0.8}
        >
          <Text style={styles.scrollToBottomText}>↓ Dernier message</Text>
        </TouchableOpacity>
      )}

      <KeyboardAvoidingView
        behavior={Platform.OS === "ios" ? "padding" : "height"}
        keyboardVerticalOffset={Platform.OS === "ios" ? 0 : 0}
        style={styles.keyboardAvoid}
      >
        <View style={styles.inputRow}>
          <TextInput
            style={styles.input}
            placeholder="Ex: Je veux aller à Paris depuis Valenciennes"
            placeholderTextColor="#999"
            value={input}
            onChangeText={setInput}
            onSubmitEditing={sendMessage}
            returnKeyType="send"
            editable={!loading}
          />
          <TouchableOpacity
            style={[styles.sendButton, loading && styles.sendButtonDisabled]}
            onPress={sendMessage}
            disabled={loading}
          >
            {loading ? (
              <ActivityIndicator size="small" color="#FFF" />
            ) : (
              <Text style={styles.sendText}>Envoyer</Text>
            )}
          </TouchableOpacity>
        </View>
      </KeyboardAvoidingView>
    </View>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: "#f2f5fd",
  },
  header: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "space-between",
    paddingTop: 20,
    height: 110,
    paddingHorizontal: 20,
    backgroundColor: "#0c131f",
  },
  headerTitle: {
    fontSize: 18,
    fontWeight: "700",
    color: "#FFF",
  },
  headerSubtitle: {
    fontSize: 14,
    color: "#87CEEB",
    marginTop: 4,
  },
  listContent: {
    paddingVertical: 16,
    paddingBottom: 24,
  },
  inputRow: {
    flexDirection: "row",
    padding: 12,
    paddingBottom: Platform.OS === "ios" ? 28 : 12,
    backgroundColor: "#FFF",
    borderTopWidth: 1,
    borderTopColor: "#E0E0E0",
    alignItems: "center",
    gap: 8,
  },
  input: {
    flex: 1,
    backgroundColor: "#F0F0F0",
    borderRadius: 24,
    paddingHorizontal: 18,
    paddingVertical: 12,
    fontSize: 16,
    maxHeight: 100,
  },
  sendButton: {
    backgroundColor: "#0c131f",
    paddingHorizontal: 20,
    paddingVertical: 12,
    borderRadius: 24,
    justifyContent: "center",
    minWidth: 90,
  },
  sendButtonDisabled: {
    color: "#8de8fe",
  },
  sendText: {
    color: "#ffffff",
    fontWeight: "600",
    fontSize: 15,
  },
  logo: {
    paddingTop: 20,
    width: 100,
    resizeMode: "contain",
  },
  csvButton: {
    backgroundColor: "rgba(255,255,255,0.2)",
    paddingHorizontal: 14,
    paddingVertical: 8,
    borderRadius: 20,
  },
  csvButtonText: {
    color: "#8de8fe",
    fontSize: 14,
    fontWeight: "600",
  },
  scrollToBottomButton: {
    position: "absolute",
    bottom: Platform.OS === "ios" ? 90 : 70,
    right: 16,
    backgroundColor: "#0c131f",
    paddingHorizontal: 14,
    paddingVertical: 10,
    borderRadius: 24,
    elevation: 4,
    shadowColor: "#000",
    shadowOffset: { width: 0, height: 2 },
    shadowOpacity: 0.25,
    shadowRadius: 4,
  },
  scrollToBottomText: {
    color: "#8de8fe",
    fontSize: 13,
    fontWeight: "600",
  },
  headerTitleContainer: {
    justifyContent: "flex-end",
    alignItems: "flex-end",
  },
  keyboardAvoid: {
    backgroundColor: "#FFF",
  },
});
