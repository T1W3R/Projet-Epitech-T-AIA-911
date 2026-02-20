import React, { useState, useRef } from "react";
import {
  View,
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
  const flatListRef = useRef(null);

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
        const aiMessage = {
          id: (Date.now() + 1).toString(),
          isUser: false,
          text: `Trajet trouvé : ${result.departure_station} → ${result.arrival_station}\nDurée : ${result.total_duration_formatted}\n${result.number_of_stops} gare(s)`,
          journey: {
            path: result.path,
            segments: result.segments,
            totalDuration: result.total_duration_formatted,
            departure: result.departure_station,
            arrival: result.arrival_station,
          },
        };
        setMessages((prev) => [...prev, aiMessage]);
      } else {
        const errorText =
          result.error ||
          "Désolé, je n'ai pas pu extraire le départ et l'arrivée. Essayez par exemple : « De Lyon à Lille » ou « Je veux aller à Paris depuis Valenciennes ».";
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
      <ChatMessage message={item.text} isUser={item.isUser} />
      {item.journey && (
        <JourneyMap
          path={item.journey.path}
          segments={item.journey.segments}
          totalDuration={item.journey.totalDuration}
          departure={item.journey.departure}
          arrival={item.journey.arrival}
        />
      )}
    </View>
  );

  return (
    <View style={styles.container}>
      <StatusBar style="#0c131f" />
      <View style={styles.header}>
        <Text style={styles.headerTitle}>SNCF Assistant</Text>
        <Text style={styles.headerSubtitle}>Trajets en langage naturel</Text>
      </View>

      <FlatList
        ref={flatListRef}
        data={messages}
        renderItem={renderItem}
        keyExtractor={(item) => item.id}
        contentContainerStyle={styles.listContent}
        onContentSizeChange={() =>
          flatListRef.current?.scrollToEnd({ animated: true })
        }
      />

      <KeyboardAvoidingView
        behavior={Platform.OS === "ios" ? "padding" : undefined}
        keyboardVerticalOffset={Platform.OS === "ios" ? 90 : 0}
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
    backgroundColor: "#F5F5F5",
  },
  header: {
    paddingTop: 50,
    paddingBottom: 16,
    paddingHorizontal: 20,
    backgroundColor: "#0c131f",
  },
  headerTitle: {
    fontSize: 22,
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
    opacity: 0.7,
  },
  sendText: {
    color: "#FFF",
    fontWeight: "600",
    fontSize: 15,
  },
});
