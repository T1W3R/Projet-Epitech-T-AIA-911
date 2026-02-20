import React, { useState } from "react";
import {
  View,
  Text,
  StyleSheet,
  TouchableOpacity,
  ScrollView,
} from "react-native";

export default function ChatMessage({ message, isUser, stationNames }) {
  const [dropdownOpen, setDropdownOpen] = useState(false);

  // Si on a des noms de gares, on extrait la partie "X gare(s)" du message
  const hasStations = stationNames && stationNames.length > 0;
  const lines = message.split("\n");
  const lastLine = lines[lines.length - 1];
  const isStationsLine =
    hasStations && lines.length > 1 && /^\d+ gare\(s\)$/.test(lastLine);
  const messagePrefix = isStationsLine
    ? lines.slice(0, -1).join("\n") + "\n"
    : null;

  return (
    <View
      style={[
        styles.container,
        isUser ? styles.userContainer : styles.aiContainer,
      ]}
    >
      <Text
        style={[styles.sender, isUser ? styles.userSender : styles.aiSender]}
      >
        {isUser ? "Vous" : "SNCF Assistant"}
      </Text>
      {messagePrefix != null ? (
        <View>
          <Text style={[styles.text, isUser ? styles.userText : styles.aiText]}>
            {messagePrefix}
          </Text>
          <TouchableOpacity
            onPress={() => setDropdownOpen((prev) => !prev)}
            style={styles.stationsToggle}
            activeOpacity={0.7}
          >
            <Text
              style={[
                styles.stationsToggleText,
                isUser ? styles.userText : styles.aiText,
              ]}
            >
              {stationNames.length} gare(s) {dropdownOpen ? "▼" : "▶"}
            </Text>
          </TouchableOpacity>
          {dropdownOpen && (
            <View style={styles.dropdown}>
              <ScrollView
                style={styles.dropdownScroll}
                nestedScrollEnabled
                showsVerticalScrollIndicator={false}
              >
                {stationNames.map((name, index) => (
                  <Text
                    key={`${name}-${index}`}
                    style={[
                      styles.stationItem,
                      isUser ? styles.userText : styles.aiText,
                    ]}
                  >
                    {index + 1}. {name}
                  </Text>
                ))}
              </ScrollView>
            </View>
          )}
        </View>
      ) : (
        <Text style={[styles.text, isUser ? styles.userText : styles.aiText]}>
          {message}
        </Text>
      )}
    </View>
  );
}

const styles = StyleSheet.create({
  container: {
    maxWidth: "85%",
    padding: 12,
    borderRadius: 16,
    marginVertical: 4,
    marginHorizontal: 16,
  },
  aiContainer: {
    alignSelf: "flex-start",
    backgroundColor: "#0c131f",
    borderBottomLeftRadius: 2,
  },
  userContainer: {
    alignSelf: "flex-end",
    backgroundColor: "#ffffff",
    borderBottomRightRadius: 2,
    borderWidth: 1,
    borderColor: "#E0E0E0",
  },
  sender: {
    fontSize: 11,
    fontWeight: "600",
    marginBottom: 4,
    textTransform: "uppercase",
  },
  aiSender: {
    color: "#8de8fe",
    fontWeight: "800",
  },
  userSender: {
    color: "#888",
    fontWeight: "800",
  },
  text: {
    fontSize: 15,
    lineHeight: 22,
  },
  aiText: {
    color: "#FFF",
  },
  userText: {
    color: "#1A1A1A",
  },
  stationsToggle: {
    paddingVertical: 4,
    marginTop: 2,
  },
  stationsToggleText: {
    fontSize: 15,
    fontWeight: "600",
    textDecorationLine: "underline",
    color: "#8de8fe",
  },
  dropdown: {
    marginTop: 8,
    padding: 12,
    backgroundColor: "rgba(0,0,0,0.06)",
    borderRadius: 8,
    maxHeight: 180,
  },
  dropdownScroll: {
    maxHeight: 160,
  },
  stationItem: {
    fontSize: 14,
    paddingVertical: 4,
    lineHeight: 20,
  },
});
