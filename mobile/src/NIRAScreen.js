
import React from 'react';

import {
  View,
  ScrollView,
  StyleSheet,
} from 'react-native';

import {
  COLORS,
  SPACING,
} from './theme';

export default function NIRAScreen({
  children,
  scrollable = false,
  style,
  contentStyle,
  contentContainerStyle,
  keyboardShouldPersistTaps = 'handled',
  keyboardDismissMode,
  refreshControl,
}) {
  const combinedContentStyle = [
    styles.content,
    contentStyle,
    contentContainerStyle,
  ];

  if (scrollable) {
    return (
      <ScrollView
        style={[styles.screen, style]}
        contentContainerStyle={combinedContentStyle}
        keyboardShouldPersistTaps={keyboardShouldPersistTaps}
        keyboardDismissMode={keyboardDismissMode}
        refreshControl={refreshControl}
      >
        {children}
      </ScrollView>
    );
  }

  return (
    <View style={[styles.screen, combinedContentStyle, style]}>
      {children}
    </View>
  );
}

const styles = StyleSheet.create({
  screen: {
    flex: 1,
    backgroundColor: COLORS.background,
  },

  content: {
    padding: SPACING.lg,
  },
});