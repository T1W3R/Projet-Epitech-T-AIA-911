import React, { useMemo, useState, useRef } from "react";
import {
  View,
  Text,
  StyleSheet,
  Dimensions,
  Platform,
  Modal,
  TouchableOpacity,
  StatusBar,
  Linking,
} from "react-native";
import MapView, { Polyline, Marker } from "react-native-maps";

const { width } = Dimensions.get("window");

const FRENCH_MONTHS = [
  "janvier",
  "février",
  "mars",
  "avril",
  "mai",
  "juin",
  "juillet",
  "août",
  "septembre",
  "octobre",
  "novembre",
  "décembre",
];

function generateUuid() {
  return "xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx".replace(/[xy]/g, (c) => {
    const r = (Math.random() * 16) | 0;
    const v = c === "x" ? r : (r & 0x3) | 0x8;
    return v.toString(16);
  });
}

function buildSncfSearchUrl(departure, arrival) {
  const now = new Date();
  const day = now.getDate();
  const month = FRENCH_MONTHS[now.getMonth()];
  const dateStr = `Le ${day} ${month}`;
  const userInput = `${departure} - ${arrival}, aller-simple, ${dateStr}, 1 voyageur`;
  const params = new URLSearchParams({
    userInput,
    itineraryId: generateUuid(),
  });
  return `https://www.sncf-connect.com/home/search?${params.toString()}`;
}

export default function JourneyMap({
  path,
  segments,
  totalDuration,
  departure,
  arrival,
  journeysOptions = [],
  via = [],
}) {
  // Trajet avec étapes = plusieurs segments OU via explicite détecté par le backend
  const hasSteps =
    (segments && segments.length > 1) || (via && via.length > 0);
  const [fullScreen, setFullScreen] = useState(false);
  const mapRef = useRef(null);
  const coordinates = useMemo(() => {
    if (!path || path.length === 0) return [];
    return path
      .filter((s) => s.lat != null && s.lon != null)
      .map((s) => ({
        latitude: parseFloat(s.lat),
        longitude: parseFloat(s.lon),
      }));
  }, [path]);

  const region = useMemo(() => {
    if (coordinates.length === 0) {
      return {
        latitude: 46.603354,
        longitude: 1.888334,
        latitudeDelta: 5,
        longitudeDelta: 5,
      };
    }
    const lats = coordinates.map((c) => c.latitude);
    const lons = coordinates.map((c) => c.longitude);
    const minLat = Math.min(...lats);
    const maxLat = Math.max(...lats);
    const minLon = Math.min(...lons);
    const maxLon = Math.max(...lons);
    const padding = 0.1;
    return {
      latitude: (minLat + maxLat) / 2,
      longitude: (minLon + maxLon) / 2,
      latitudeDelta: Math.max((maxLat - minLat) * 1.5 + padding, 0.5),
      longitudeDelta: Math.max((maxLon - minLon) * 1.5 + padding, 0.5),
    };
  }, [coordinates]);

  if (!path || path.length === 0) return null;

  // La carte native ne fonctionne pas sur le web
  if (Platform.OS === "web") {
    return (
      <View style={styles.container}>
        <View style={styles.header}>
          <Text style={styles.title}>Trajet SNCF</Text>
          <Text style={styles.subtitle}>
            {departure} → {arrival}
            {via?.length > 0 && (
              <Text style={styles.viaText}> (via {via.join(", ")})</Text>
            )}
          </Text>
          <Text style={styles.duration}>Durée totale : {totalDuration}</Text>
        </View>
        <View
          style={[
            styles.map,
            { justifyContent: "center", alignItems: "center" },
          ]}
        >
          <Text style={{ color: "#666" }}>
            Carte disponible sur Android/iOS
          </Text>
        </View>
        {journeysOptions.length > 0 && (
          <View style={styles.journeysSection}>
            <Text style={styles.journeysTitle}>
              Horaires de départ les plus proches
            </Text>
            {journeysOptions.map((opt, i) => (
              <View key={i} style={styles.journeyOption}>
                <Text style={styles.journeyOptionTime}>
                  {hasSteps
                    ? opt.departure_time
                    : `${opt.departure_time} → ${opt.arrival_time}`}
                </Text>
                {!hasSteps && (
                  <Text style={styles.journeyOptionDuration}>
                    Durée : {opt.duration_formatted}
                  </Text>
                )}
              </View>
            ))}
            {!(via && via.length > 0) && (
              <TouchableOpacity
                style={styles.buyButton}
                onPress={() =>
                  Linking.openURL(buildSncfSearchUrl(departure, arrival))
                }
                activeOpacity={0.8}
              >
                <Text style={styles.buyButtonText}>🎫 Acheter les billets</Text>
              </TouchableOpacity>
            )}
          </View>
        )}
        {((segments && segments.length > 0) || (via?.length > 0)) && (
          <View style={styles.segments}>
            <Text style={styles.segmentsTitle}>Étapes</Text>
            {segments && segments.length > 0 ? (
              segments.map((seg, i) => (
                <View key={i} style={styles.segment}>
                  <Text style={styles.segmentText}>
                    {seg.from} → {seg.to}
                  </Text>
                  <Text style={styles.segmentDuration}>
                    {seg.duration_formatted}
                  </Text>
                </View>
              ))
            ) : (
              <View style={styles.segment}>
                <Text style={styles.segmentText}>
                  {departure} → {via.join(" → ")} → {arrival}
                </Text>
              </View>
            )}
          </View>
        )}
      </View>
    );
  }

  const resetMapView = () => {
    mapRef.current?.animateToRegion(region, 500);
  };

  const mapContent = (mapStyle) => (
    <MapView
      ref={mapRef}
      style={mapStyle}
      initialRegion={region}
      showsUserLocation={false}
    >
      {coordinates.length > 1 && (
        <Polyline
          coordinates={coordinates}
          strokeColor="#003366"
          strokeWidth={4}
          lineCap="round"
          lineJoin="round"
        />
      )}
      {path.map((station, index) => {
        if (station.lat == null || station.lon == null) return null;
        const isFirst = index === 0;
        const isLast = index === path.length - 1;
        return (
          <Marker
            key={`${station.station_id || "station"}-${index}`}
            coordinate={{
              latitude: parseFloat(station.lat),
              longitude: parseFloat(station.lon),
            }}
            title={station.station_name}
            pinColor={isFirst ? "#28a745" : isLast ? "#dc3545" : "#003366"}
          />
        );
      })}
    </MapView>
  );

  return (
    <View style={styles.container}>
      <View style={styles.header}>
        <Text style={styles.title}>Trajet SNCF</Text>
        <Text style={styles.subtitle}>
          {departure} → {arrival}
          {via?.length > 0 && (
            <Text style={styles.viaText}> (via {via.join(", ")})</Text>
          )}
        </Text>
        <Text style={styles.duration}>Durée totale : {totalDuration}</Text>
      </View>
      <View style={styles.mapWrapper}>
        {!fullScreen && mapContent(styles.map)}
        <View style={styles.mapButtonsRowTrajet}>
          <TouchableOpacity
            style={styles.resetViewButton}
            onPress={resetMapView}
            activeOpacity={0.8}
          >
            <Text style={styles.mapButtonText}>📍 Vue trajet</Text>
          </TouchableOpacity>
        </View>
        <View style={styles.mapButtonsRow}>
          <TouchableOpacity
            style={styles.fullScreenButton}
            onPress={() => setFullScreen(true)}
            activeOpacity={0.8}
          >
            <Text style={[styles.mapButtonText, { fontWeight: 900 }]}>⛶</Text>
          </TouchableOpacity>
        </View>
      </View>
      {journeysOptions.length > 0 && (
        <View style={styles.journeysSection}>
          <Text style={styles.journeysTitle}>
            Horaires de départ les plus proches
          </Text>
          {journeysOptions.map((opt, i) => (
            <View key={i} style={styles.journeyOption}>
              <Text style={styles.journeyOptionTime}>
                {hasSteps
                  ? opt.departure_time
                  : `${opt.departure_time} → ${opt.arrival_time}`}
              </Text>
              {!hasSteps && (
                <Text style={styles.journeyOptionDuration}>
                  Durée : {opt.duration_formatted}
                </Text>
              )}
            </View>
          ))}
          {!(via && via.length > 0) && (
            <TouchableOpacity
              style={styles.buyButton}
              onPress={() =>
                Linking.openURL(buildSncfSearchUrl(departure, arrival))
              }
              activeOpacity={0.8}
            >
              <Text style={styles.buyButtonText}>🎫 Acheter les billets</Text>
            </TouchableOpacity>
          )}
        </View>
      )}
      <Modal
        visible={fullScreen}
        animationType="fade"
        transparent={false}
        onRequestClose={() => setFullScreen(false)}
      >
        <StatusBar hidden={fullScreen} />
        <View style={styles.modalContainer}>
          <View style={styles.modalHeader}>
            <Text style={styles.modalTitle}>
              {departure} → {arrival}
              {via?.length > 0 && (
                <Text style={styles.viaText}> (via {via.join(", ")})</Text>
              )}
            </Text>
            <View style={styles.modalButtonsRowTrajet}>
              <TouchableOpacity
                style={styles.closeButton}
                onPress={() => setFullScreen(false)}
                activeOpacity={0.8}
              >
                <Text style={styles.closeButtonText}>✕ Fermer</Text>
              </TouchableOpacity>
            </View>
          </View>
          <View style={styles.boutonFocus}>
            <TouchableOpacity
              style={styles.modalResetButton}
              onPress={resetMapView}
              activeOpacity={0.8}
            >
              <Text style={styles.closeButtonText}>📍 Vue trajet</Text>
            </TouchableOpacity>
          </View>
          {mapContent(styles.mapFullScreen)}
        </View>
      </Modal>
      {((segments && segments.length > 0) || (via?.length > 0)) && (
        <View style={styles.segments}>
          <Text style={styles.segmentsTitle}>Étapes</Text>
          {segments && segments.length > 0 ? (
            segments.map((seg, i) => (
              <View key={i} style={styles.segment}>
                <Text style={styles.segmentText}>
                  {seg.from} → {seg.to}
                </Text>
                <Text style={styles.segmentDuration}>
                  {seg.duration_formatted}
                </Text>
              </View>
            ))
          ) : (
            <View style={styles.segment}>
              <Text style={styles.segmentText}>
                {departure} → {via.join(" → ")} → {arrival}
              </Text>
            </View>
          )}
        </View>
      )}
    </View>
  );
}

const styles = StyleSheet.create({
  container: {
    margin: 16,
    marginTop: 8,
    borderRadius: 12,
    overflow: "hidden",
    backgroundColor: "#FFF",
    borderWidth: 1,
    borderColor: "#E0E0E0",
  },
  header: {
    padding: 12,
    backgroundColor: "#F8F9FA",
  },
  title: {
    fontSize: 16,
    fontWeight: "700",
    color: "#003366",
  },
  subtitle: {
    fontSize: 14,
    color: "#333",
    marginTop: 2,
  },
  viaText: {
    color: "#003366",
    fontStyle: "italic",
  },
  duration: {
    fontSize: 13,
    color: "#28a745",
    fontWeight: "600",
    marginTop: 4,
  },
  mapWrapper: {
    position: "relative",
  },
  mapButtonsRow: {
    position: "absolute",
    top: 12,
    right: 16,
    flexDirection: "row",
    gap: 8,
  },
  mapButtonsRowTrajet: {
    position: "absolute",
    top: 12,
    left: 16,
    flexDirection: "row",
    gap: 8,
  },
  resetViewButton: {
    backgroundColor: "#0c131f",
    paddingHorizontal: 14,
    paddingVertical: 8,
    borderRadius: 8,
  },

  map: {
    width: width - 32,
    height: 220,
    alignSelf: "center",
  },
  mapFullScreen: {
    width,
    flex: 1,
  },
  fullScreenButton: {
    backgroundColor: "#0c131f",
    paddingHorizontal: 14,
    paddingVertical: 8,
    borderRadius: 8,
  },
  mapButtonText: {
    color: "#ffffff",
    fontSize: 13,
    fontWeight: "600",
  },
  modalContainer: {
    flex: 1,
    backgroundColor: "#FFF",
  },
  modalHeader: {
    flexDirection: "row",
    justifyContent: "space-between",
    alignItems: "center",
    paddingHorizontal: 16,
    paddingVertical: 12,
    paddingTop: Platform.OS === "ios" ? 40 : 16,
    backgroundColor: "#F8F9FA",
    borderBottomWidth: 1,
    borderBottomColor: "#E0E0E0",
  },
  modalTitle: {
    fontSize: 16,
    fontWeight: "700",
    color: "#003366",
    flex: 1,
  },
  modalButtonsRow: {
    flexDirection: "row",
    alignItems: "center",
    gap: 8,
  },
  boutonFocus: {
    position: "absolute",
    bottom: 50,
    right: 16,
    flexDirection: "row",
    gap: 8,
    zIndex: 1000,
  },
  modalResetButton: {
    backgroundColor: "#0c131f",
    paddingHorizontal: 14,
    paddingVertical: 8,
    borderRadius: 8,
  },
  closeButton: {
    backgroundColor: "#0c131f",
    paddingHorizontal: 16,
    paddingVertical: 8,
    borderRadius: 8,
  },
  closeButtonText: {
    color: "#FFF",
    fontSize: 14,
    fontWeight: "600",
  },
  segments: {
    padding: 12,
    borderTopWidth: 1,
    borderTopColor: "#E0E0E0",
  },
  segmentsTitle: {
    fontSize: 13,
    fontWeight: "600",
    color: "#666",
    marginBottom: 8,
  },
  segment: {
    flexDirection: "row",
    justifyContent: "space-between",
    paddingVertical: 4,
  },
  segmentText: {
    fontSize: 13,
    color: "#333",
    flex: 1,
  },
  segmentDuration: {
    fontSize: 13,
    color: "#003366",
    fontWeight: "600",
  },
  journeysSection: {
    padding: 12,
    borderTopWidth: 1,
    borderTopColor: "#E0E0E0",
    backgroundColor: "#F8F9FA",
  },
  journeysTitle: {
    fontSize: 13,
    fontWeight: "600",
    color: "#666",
    marginBottom: 8,
  },
  journeyOption: {
    flexDirection: "row",
    justifyContent: "space-between",
    alignItems: "center",
    paddingVertical: 6,
    paddingHorizontal: 8,
    backgroundColor: "#FFF",
    borderRadius: 6,
    marginBottom: 6,
    borderWidth: 1,
    borderColor: "#E0E0E0",
  },
  journeyOptionTime: {
    fontSize: 14,
    fontWeight: "600",
    color: "#003366",
  },
  journeyOptionDuration: {
    fontSize: 12,
    color: "#666",
  },
  buyButton: {
    backgroundColor: "#0c131f",
    paddingVertical: 12,
    borderRadius: 8,
    alignItems: "center",
    marginTop: 8,
  },
  buyButtonText: {
    color: "#ffffff",
    fontSize: 15,
    fontWeight: "600",
  },
});
