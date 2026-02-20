import React, { useMemo } from 'react';
import { View, Text, StyleSheet, Dimensions, Platform } from 'react-native';
import MapView, { Polyline, Marker } from 'react-native-maps';

const { width } = Dimensions.get('window');

export default function JourneyMap({ path, segments, totalDuration, departure, arrival }) {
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
  if (Platform.OS === 'web') {
    return (
      <View style={styles.container}>
        <View style={styles.header}>
          <Text style={styles.title}>Trajet SNCF</Text>
          <Text style={styles.subtitle}>
            {departure} → {arrival}
          </Text>
          <Text style={styles.duration}>Durée totale : {totalDuration}</Text>
        </View>
        <View style={[styles.map, { justifyContent: 'center', alignItems: 'center' }]}>
          <Text style={{ color: '#666' }}>Carte disponible sur Android/iOS</Text>
        </View>
        {segments && segments.length > 0 && (
          <View style={styles.segments}>
            <Text style={styles.segmentsTitle}>Étapes</Text>
            {segments.map((seg, i) => (
              <View key={i} style={styles.segment}>
                <Text style={styles.segmentText}>
                  {seg.from} → {seg.to}
                </Text>
                <Text style={styles.segmentDuration}>{seg.duration_formatted}</Text>
              </View>
            ))}
          </View>
        )}
      </View>
    );
  }

  return (
    <View style={styles.container}>
      <View style={styles.header}>
        <Text style={styles.title}>Trajet SNCF</Text>
        <Text style={styles.subtitle}>
          {departure} → {arrival}
        </Text>
        <Text style={styles.duration}>Durée totale : {totalDuration}</Text>
      </View>
      <MapView
        style={styles.map}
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
              key={station.station_id || index}
              coordinate={{
                latitude: parseFloat(station.lat),
                longitude: parseFloat(station.lon),
              }}
              title={station.station_name}
              pinColor={isFirst ? '#28a745' : isLast ? '#dc3545' : '#003366'}
            />
          );
        })}
      </MapView>
      {segments && segments.length > 0 && (
        <View style={styles.segments}>
          <Text style={styles.segmentsTitle}>Étapes</Text>
          {segments.map((seg, i) => (
            <View key={i} style={styles.segment}>
              <Text style={styles.segmentText}>
                {seg.from} → {seg.to}
              </Text>
              <Text style={styles.segmentDuration}>{seg.duration_formatted}</Text>
            </View>
          ))}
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
    overflow: 'hidden',
    backgroundColor: '#FFF',
    borderWidth: 1,
    borderColor: '#E0E0E0',
  },
  header: {
    padding: 12,
    backgroundColor: '#F8F9FA',
  },
  title: {
    fontSize: 16,
    fontWeight: '700',
    color: '#003366',
  },
  subtitle: {
    fontSize: 14,
    color: '#333',
    marginTop: 2,
  },
  duration: {
    fontSize: 13,
    color: '#28a745',
    fontWeight: '600',
    marginTop: 4,
  },
  map: {
    width: width - 32,
    height: 220,
    alignSelf: 'center',
  },
  segments: {
    padding: 12,
    borderTopWidth: 1,
    borderTopColor: '#E0E0E0',
  },
  segmentsTitle: {
    fontSize: 13,
    fontWeight: '600',
    color: '#666',
    marginBottom: 8,
  },
  segment: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    paddingVertical: 4,
  },
  segmentText: {
    fontSize: 13,
    color: '#333',
    flex: 1,
  },
  segmentDuration: {
    fontSize: 13,
    color: '#003366',
    fontWeight: '600',
  },
});
