
import React from 'react';

import {
  StyleSheet,
  Text,
  View,
} from 'react-native';

import {
  COLORS,
  SPACING,
  RADIUS,
  TYPOGRAPHY,
} from './theme';

const NetworkStatusBanner = ({
  isOffline,
}) => {
  if (!isOffline) {
    return null;
  }

  return (
    <View
      style={styles.container}
      accessibilityRole="alert"
      accessibilityLabel="No internet connection"
    >
      <Text style={styles.title}>
        No internet connection
      </Text>

      <Text style={styles.message}>
        Check your network connection.
        The app will reconnect automatically
        when internet access is restored.
      </Text>
    </View>
  );
};

const styles = StyleSheet.create({
  container: {
    marginHorizontal: SPACING.lg,
    marginTop: SPACING.md,
    marginBottom: SPACING.sm,
    paddingHorizontal: SPACING.md,
    paddingVertical: SPACING.md,
    borderRadius: RADIUS.md,
    backgroundColor: '#FDECEC',
    borderWidth: 1,
    borderColor: '#F0C8C8',
  },

  title: {
    fontSize: TYPOGRAPHY.small,
    fontWeight: '700',
    color: COLORS.error,
    marginBottom: SPACING.xs,
  },

  message: {
    fontSize: TYPOGRAPHY.caption,
    lineHeight: 18,
    color: '#7F1D1D',
  },
});

export default NetworkStatusBanner;