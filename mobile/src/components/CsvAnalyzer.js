import React, { useState } from "react";
import {
  View,
  Text,
  TouchableOpacity,
  Modal,
  StyleSheet,
  ScrollView,
  ActivityIndicator,
} from "react-native";
import * as DocumentPicker from "expo-document-picker";
import { API_BASE_URL } from "../config";
import { analyzeCsvFile } from "../api/csvApi";

export default function CsvAnalyzer({ visible, onClose }) {
  const [loading, setLoading] = useState(false);
  const [results, setResults] = useState(null);
  const [error, setError] = useState(null);

  const pickAndAnalyze = async () => {
    try {
      const result = await DocumentPicker.getDocumentAsync({
        type: "text/csv",
        copyToCacheDirectory: true,
      });

      if (result.canceled) return;

      const file = result.assets[0];
      setLoading(true);
      setError(null);
      setResults(null);

      const data = await analyzeCsvFile(file.uri);
      setResults(data);
    } catch (err) {
      const msg = err.message || "Erreur lors de l'analyse";
      const hint =
        msg === "Network request failed"
          ? ` Backend: ${API_BASE_URL} — Appareil physique: utilisez l'IP du PC (ipconfig) dans config.js. Émulateur: 10.0.2.2 (Android) ou 127.0.0.1 (iOS).`
          : "";
      setError(msg + hint);
      setResults(null);
    } finally {
      setLoading(false);
    }
  };

  const handleClose = () => {
    setResults(null);
    setError(null);
    onClose();
  };

  const getOutputStyle = (output) => {
    if (output === "Invalide") return styles.outputInvalid;
    if (output.includes(" - ") && output.split(" - ").length > 2) {
      return styles.outputWithEtapes;
    }
    return styles.outputSimple;
  };

  return (
    <Modal visible={visible} animationType="slide" transparent>
      <View style={styles.overlay}>
        <View style={styles.modal}>
          <View style={styles.header}>
            <Text style={styles.title}>Analyse CSV</Text>
            <TouchableOpacity onPress={handleClose} style={styles.closeBtn}>
              <Text style={styles.closeText}>✕</Text>
            </TouchableOpacity>
          </View>

          <Text style={styles.subtitle}>
            Déposez un fichier CSV avec une phrase par ligne. Chaque phrase sera
            analysée et classée.
          </Text>

          <TouchableOpacity
            style={[styles.pickButton, loading && styles.pickButtonDisabled]}
            onPress={pickAndAnalyze}
            disabled={loading}
          >
            {loading ? (
              <ActivityIndicator color="#FFF" />
            ) : (
              <Text style={styles.pickButtonText}>📄 Choisir un fichier CSV</Text>
            )}
          </TouchableOpacity>

          {error && (
            <View style={styles.errorBox}>
              <Text style={styles.errorText}>{error}</Text>
            </View>
          )}

          {results && results.results && (
            <ScrollView style={styles.resultsScroll} showsVerticalScrollIndicator>
              <Text style={styles.resultsTitle}>
                Résultats ({results.total} ligne{results.total > 1 ? "s" : ""})
              </Text>
              {results.results.map((r, i) => (
                <View key={i} style={styles.resultRow}>
                  <Text style={styles.lineNum}>{r.line}.</Text>
                  <View style={styles.resultContent}>
                    {r.phrase ? (
                      <Text style={styles.phrase} numberOfLines={2}>
                        {r.phrase}
                      </Text>
                    ) : null}
                    <Text style={[styles.output, getOutputStyle(r.output)]}>
                      {r.output}
                    </Text>
                  </View>
                </View>
              ))}
            </ScrollView>
          )}

          {results && results.error && (
            <Text style={styles.errorText}>{results.error}</Text>
          )}
        </View>
      </View>
    </Modal>
  );
}

const styles = StyleSheet.create({
  overlay: {
    flex: 1,
    backgroundColor: "rgba(0,0,0,0.5)",
    justifyContent: "flex-end",
  },
  modal: {
    backgroundColor: "#FFF",
    borderTopLeftRadius: 20,
    borderTopRightRadius: 20,
    maxHeight: "85%",
    padding: 20,
  },
  header: {
    flexDirection: "row",
    justifyContent: "space-between",
    alignItems: "center",
    marginBottom: 12,
  },
  title: {
    fontSize: 22,
    fontWeight: "700",
    color: "#0c131f",
  },
  closeBtn: {
    padding: 8,
  },
  closeText: {
    fontSize: 20,
    color: "#666",
  },
  subtitle: {
    fontSize: 14,
    color: "#666",
    marginBottom: 20,
    lineHeight: 20,
  },
  pickButton: {
    backgroundColor: "#0c131f",
    paddingVertical: 14,
    borderRadius: 12,
    alignItems: "center",
    marginBottom: 16,
  },
  pickButtonDisabled: {
    opacity: 0.7,
  },
  pickButtonText: {
    color: "#FFF",
    fontSize: 16,
    fontWeight: "600",
  },
  errorBox: {
    backgroundColor: "#FFF0F0",
    padding: 12,
    borderRadius: 8,
    marginBottom: 12,
  },
  errorText: {
    color: "#c00",
    fontSize: 14,
  },
  resultsScroll: {
    maxHeight: 400,
  },
  resultsTitle: {
    fontSize: 16,
    fontWeight: "600",
    color: "#0c131f",
    marginBottom: 12,
  },
  resultRow: {
    flexDirection: "row",
    paddingVertical: 10,
    borderBottomWidth: 1,
    borderBottomColor: "#EEE",
    gap: 12,
  },
  lineNum: {
    fontSize: 14,
    color: "#999",
    minWidth: 28,
  },
  resultContent: {
    flex: 1,
  },
  phrase: {
    fontSize: 13,
    color: "#666",
    marginBottom: 4,
  },
  output: {
    fontSize: 15,
    fontWeight: "600",
  },
  outputSimple: {
    color: "#0c131f",
  },
  outputWithEtapes: {
    color: "#1a5f7a",
  },
  outputInvalid: {
    color: "#c00",
  },
});
