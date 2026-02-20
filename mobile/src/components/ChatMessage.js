import React from "react";
import { View, Text, StyleSheet } from "react-native";

export default function ChatMessage({ message, isUser }) {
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
      <Text style={[styles.text, isUser ? styles.userText : styles.aiText]}>
        {message}
      </Text>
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
  userContainer: {
    alignSelf: "flex-end",
    backgroundColor: "#0c131f",
    borderBottomRightRadius: 4,
  },
  aiContainer: {
    alignSelf: "flex-start",
    backgroundColor: "#E8E8E8",
    borderBottomLeftRadius: 4,
  },
  sender: {
    fontSize: 11,
    fontWeight: "600",
    marginBottom: 4,
    textTransform: "uppercase",
  },
  userSender: {
    color: "#8de8fe",
  },
  aiSender: {
    color: "#888",
  },
  text: {
    fontSize: 15,
    lineHeight: 22,
  },
  userText: {
    color: "#FFF",
  },
  aiText: {
    color: "#1A1A1A",
  },
});
