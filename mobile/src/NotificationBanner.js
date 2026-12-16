
import React, { useEffect } from 'react';

import {
  Pressable,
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

const NotificationBanner = ({
  visible,
  type = 'info',
  message = '',
  onDismiss,
  duration = 3000,
}) => {
  useEffect(() => {
    if (!visible || !message || !onDismiss) {
      return undefined;
    }

    const timer = setTimeout(() => {
      onDismiss();
    }, duration);

    return () => clearTimeout(timer);
  }, [
    visible,
    message,
    onDismiss,
    duration,
  ]);

  if (!visible || !message) {
    return null;
  }

  return (
    <View
      style={[
        styles.container,
        type === 'success' && styles.successContainer,
        type === 'error' && styles.errorContainer,
      ]}
      accessibilityRole="alert"
      accessibilityLiveRegion="polite"
    >
      <Text style={styles.message}>
        {message}
      </Text>

      <Pressable
        onPress={onDismiss}
        accessibilityRole="button"
        accessibilityLabel="Dismiss notification"
        hitSlop={8}
      >
        <Text style={styles.dismiss}>
          ×
        </Text>
      </Pressable>
    </View>
  );
};

const styles = StyleSheet.create({
  container: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    marginHorizontal: SPACING.lg,
    marginBottom: SPACING.md,
    paddingHorizontal: SPACING.md,
    paddingVertical: SPACING.md,
    borderRadius: RADIUS.md,
    backgroundColor: '#E8EEF7',
  },

  successContainer: {
    backgroundColor: '#E8F5E9',
  },

  errorContainer: {
    backgroundColor: '#FDECEC',
  },

  message: {
    flex: 1,
    fontSize: TYPOGRAPHY.small,
    lineHeight: 20,
    color: COLORS.text,
  },

  dismiss: {
    marginLeft: SPACING.md,
    fontSize: 22,
    lineHeight: 22,
    color: COLORS.textSecondary,
  },
});

export default NotificationBanner;