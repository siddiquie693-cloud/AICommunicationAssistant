
import { StatusBar } from 'expo-status-bar';

import {
  Alert,
  Pressable,
  StyleSheet,
  Text,
  TextInput,
  View,
} from 'react-native';

import {
  useEffect,
  useState,
} from 'react';

import {
  NavigationContainer,
} from '@react-navigation/native';

import {
  createNativeStackNavigator,
} from '@react-navigation/native-stack';

import {
  COLORS,
  SPACING,
  RADIUS,
  TYPOGRAPHY,
} from './src/theme';

import {
  login,
  getCurrentUser,
} from './src/auth';

import HomeScreen from './src/HomeScreen';

import NIRAPersonalProfileScreen from './src/NIRAPersonalProfileScreen';

import {
  getAccessToken,
  saveTokens,
  clearTokens,
} from './src/storage';

import {
  setSessionExpiredHandler,
} from './src/session';

import {
  registerNiraDevice,
} from './src/deviceRegistration';

import {
  subscribeToNetworkState,
} from './src/network';

import NetworkStatusBanner from './src/NetworkStatusBanner';

const Stack = createNativeStackNavigator();

export default function App() {
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [loading, setLoading] = useState(false);
  const [isAuthenticated, setIsAuthenticated] = useState(false);
  const [isInitializing, setIsInitializing] = useState(true);
  const [isOffline, setIsOffline] = useState(false);
  const [deviceStatus, setDeviceStatus] = useState('pending');

  useEffect(() => {
    let mounted = true;

    const checkAuthentication = async () => {
      try {
        const token = await getAccessToken();

        if (!token) {
          if (mounted) {
            setIsAuthenticated(false);
          }
          return;
        }

        // Verify the existing user session first.
        await getCurrentUser(token);

        if (mounted) {
          setIsAuthenticated(true);
        }

        // Device verification is a separate operation.
        try {
          await registerNiraDevice();

          if (mounted) {
            setDeviceStatus('verified');
          }
        } catch (registrationError) {
          console.log(
            '[DEVICE REGISTRATION ERROR]',
            registrationError?.message
          );

          if (mounted) {
            setDeviceStatus(
              registrationError?.status === 403
                ? 'rejected'
                : 'pending'
            );
          }
        }
      } catch (error) {
        console.log(
          '[AUTHENTICATION ERROR]',
          error?.message
        );

        if (mounted) {
          setIsAuthenticated(false);
        }
      } finally {
        if (mounted) {
          setIsInitializing(false);
        }
      }
    };

    checkAuthentication();

    const unsubscribe = subscribeToNetworkState((state) => {
      if (!mounted) {
        return;
      }

      const offline =
        !state.isConnected ||
        state.isInternetReachable === false;

      setIsOffline(offline);
    });

    setSessionExpiredHandler(() => {
      if (!mounted) {
        return;
      }

      setIsAuthenticated(false);

      Alert.alert(
        'Session expired',
        'Your session has expired. Please log in again.'
      );
    });

    return () => {
      mounted = false;
      unsubscribe();
      setSessionExpiredHandler(null);
    };
  },[]);

  const handleLogin = async () => {
    if (!username.trim() || !password) {
      Alert.alert(
        'Login required',
        'Please enter your username and password.'
      );
      return;
    }

    try {
      setLoading(true);

      const data = await login(
        username.trim(),
        password
      );

      await saveTokens(
        data.access,
        data.refresh
      );

      // Credentials are accepted and tokens are saved.
      setIsAuthenticated(true);
      setDeviceStatus('pending');

      try {
        await registerNiraDevice();

        setDeviceStatus('verified');

        Alert.alert(
          'Login successful',
          'Your account and device have been verified.'
        );
      } catch (registrationError) {
        console.log(
          '[DEVICE REGISTRATION ERROR]',
          registrationError?.message
        );

        const rejected = registrationError?.status === 403;

        setDeviceStatus(
          rejected ? 'rejected' : 'pending'
        );

        Alert.alert(
          rejected ? 'Device verification rejected' : 'Login successful',
          rejected
            ? 'Your account is authenticated, but this device was rejected. Protected actions must remain disabled.'
            : 'Your account is authenticated, but device verification is pending. Protected actions must remain disabled.'
        );
      }
    } catch (error) {
      console.log(
        '[LOGIN ERROR]',
        error?.message || String(error)
      );

      Alert.alert(
        'Login failed',
        error?.message || 'Unable to sign in. Please try again.'
      );
    } finally {
      setLoading(false);
    }
  };

  if (isInitializing) {
    return (
      <View
        style={{
          flex: 1,
          justifyContent: 'center',
          alignItems: 'center',
          backgroundColor: COLORS.background,
        }}
      >
        <Text
          style={{
            fontSize: 18,
            color: COLORS.primary,
            fontWeight: '600',
          }}
        >
          NIRA AI
        </Text>

        <Text
          style={{
            marginTop: 10,
            color: COLORS.textSecondary,
          }}
        >
          Checking your session...
        </Text>
      </View>
    );
  }

  if (isAuthenticated) {
    return (
      <View style={styles.authenticatedContainer}>
        <NetworkStatusBanner
          isOffline={isOffline}
        />

        <View style={styles.homeContainer}>
          <NavigationContainer>
            <Stack.Navigator
              initialRouteName="Home"
              screenOptions={{
                headerShown: false,
              }}
            >
              <Stack.Screen name="Home">
                {(props) => (
                  <HomeScreen
                    {...props}
                    deviceStatus={deviceStatus}
                    onLogout={async () => {
                      try {
                        await clearTokens();
                        setIsAuthenticated(false);
                        setDeviceStatus('pending');
                      } catch (error) {
                        Alert.alert(
                          'Logout failed',
                          'Unable to clear your session. Please try again.'

                        );
                      }
                    }}
                    onOpenNIRAPersonalProfile={() => {
                      props.navigation.navigate(
                        'NIRAPersonalProfile'
                      );
                    }}
                  />
                )}
              </Stack.Screen>

              <Stack.Screen name="NIRAPersonalProfile">
                {(props) => (
                  <NIRAPersonalProfileScreen
                    {...props}
                    onBack={() => {
                      props.navigation.goBack();
                    }}
                  />
                )}
              </Stack.Screen>
            </Stack.Navigator>
          </NavigationContainer>
        </View>
      </View>
    );
  }

  return (
    <View style={styles.container}>
      <StatusBar style="dark" />

      <NetworkStatusBanner
        isOffline={isOffline}
      />

      <Text style={styles.title}>
        NIRA AI
      </Text>

      <Text style={styles.subtitle}>
        Sign in to continue
      </Text>

      <View style={styles.card}>
        <Text style={styles.label}>
          Username
        </Text>

        <TextInput
          style={styles.input}
          placeholder="Enter username"
          placeholderTextColor={COLORS.textSecondary}
          value={username}
          onChangeText={setUsername}
          autoCapitalize="none"
          autoCorrect={false}
          editable={!loading}
          accessibilityLabel="Username"
        />

        <Text style={styles.label}>
          Password
        </Text>

        <TextInput
          style={styles.input}
          placeholder="Enter password"
          placeholderTextColor={COLORS.textSecondary}
          value={password}
          onChangeText={setPassword}
          secureTextEntry
          editable={!loading}
          accessibilityLabel="Password"
        />

        <Pressable
          style={[
            styles.button,
            (loading || isOffline) &&
              styles.buttonDisabled,
          ]}
          onPress={handleLogin}
          disabled={loading || isOffline}
          accessibilityRole="button"
          accessibilityLabel="Sign in"
          accessibilityState={{
            disabled: loading || isOffline,
            busy: loading,
          }}
        >
          <Text style={styles.buttonText}>
            {loading ? 'Signing in...' : 'Sign In'}
          </Text>
        </Pressable>
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  authenticatedContainer: {
    flex: 1,
    backgroundColor: COLORS.background,
  },

  homeContainer: {
    flex: 1,
  },

  container: {
    flex: 1,
    backgroundColor: COLORS.background,
    paddingHorizontal: SPACING.xl,
    paddingTop: 60,
    justifyContent: 'center',
  },

  title: {
    fontSize: TYPOGRAPHY.display,
    fontWeight: '800',
    color: COLORS.primary,
    marginBottom: SPACING.sm,
  },

  subtitle: {
    fontSize: TYPOGRAPHY.body,
    color: COLORS.textSecondary,
    marginBottom: SPACING.xxl + SPACING.sm,
  },

  card: {
    backgroundColor: COLORS.surface,
    borderRadius: RADIUS.xl,
    padding: SPACING.xl,
    borderWidth: 1,
    borderColor: COLORS.border,
  },

  label: {
    fontSize: TYPOGRAPHY.small,
    fontWeight: '700',
    color: COLORS.text,
    marginBottom: SPACING.sm,
  },

  input: {
    minHeight: 52,
    borderWidth: 1,
    borderColor: COLORS.border,
    borderRadius: RADIUS.md,
    paddingHorizontal: SPACING.lg,
    fontSize: TYPOGRAPHY.body,
    marginBottom: SPACING.xl,
    backgroundColor: COLORS.background,
    color: COLORS.text,
  },

  button: {
    backgroundColor: COLORS.primary,
    borderRadius: RADIUS.md,
    minHeight: 54,
    paddingVertical: SPACING.lg,
    marginTop: SPACING.xs,
    alignItems: 'center',
    justifyContent: 'center',
  },

  buttonDisabled: {
    opacity: 0.6,
  },

  buttonText: {
    color: COLORS.white,
    fontSize: TYPOGRAPHY.body,
    fontWeight: '700',
    textAlign: 'center',
  },
});