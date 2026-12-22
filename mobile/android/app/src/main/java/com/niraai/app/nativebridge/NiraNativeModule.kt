package com.niraai.app.nativebridge

import java.util.UUID

import android.os.Build
import com.facebook.react.bridge.Promise
import com.facebook.react.bridge.ReactApplicationContext
import com.facebook.react.bridge.ReactContextBaseJavaModule
import com.facebook.react.bridge.ReactMethod
import com.facebook.react.bridge.Arguments
import com.facebook.react.bridge.WritableArray

class NiraNativeModule(reactContext: ReactApplicationContext) : ReactContextBaseJavaModule(reactContext) {
    override fun getName(): String = "NiraNative"

    @ReactMethod
    fun getSupportedActions(promise: Promise) {
        try {
            val actions: WritableArray = Arguments.createArray()

            NiraActionDispatcher(reactApplicationContext)
                .getSupportedActions()
                .forEach { action ->
                    actions.pushString(action)
                }

            promise.resolve(actions)
        } catch (error: Exception) {
            promise.reject("NIRA_ACTION_REGISTRY_ERROR", error)
        }
    }

    @ReactMethod
    fun getNativeInfo(promise: Promise) {
        try {
            val info = Arguments.createMap().apply {
                putString("platform", "android")
                putInt("sdkVersion", Build.VERSION.SDK_INT)
                putString("manufacturer", Build.MANUFACTURER)
                putString("deviceModel", Build.MODEL)
                putString("packageName", reactApplicationContext.packageName)
            }
            promise.resolve(info)
        } catch (error: Exception) {
            promise.reject("NIRA_NATIVE_ERROR", error)
        }
    }

    @ReactMethod
    fun generateDeviceId(promise: Promise) {
        try {
            promise.resolve(UUID.randomUUID().toString())
        } catch (error: Exception) {
            promise.reject("NIRA_DEVICE_ID_ERROR", error)
        }
    }

    @ReactMethod
    fun openApp(packageName: String, actionId: String, promise: Promise) {
        try {
            val result = NiraActionDispatcher(reactApplicationContext)
                .openApp(packageName, actionId)

            val response = Arguments.createMap().apply {
                putString("actionId", result.actionId)
                putString("actionType", result.actionType)
                putString("status", result.status)
                putString("message", result.message)

                val dataMap = Arguments.createMap()
                result.data.forEach { (key, value) ->
                    dataMap.putString(key, value)
                }
                putMap("data", dataMap)
            }

            promise.resolve(response)
        } catch (error: Exception) {
            promise.reject("NIRA_OPEN_APP_ERROR", error)
        }
    }

    @ReactMethod
    fun openCamera(
        actionId: String,
        confirmed: Boolean,
        promise: Promise
    ) {
        try {
            val result = NiraActionDispatcher(reactApplicationContext)
                .openCamera(actionId, confirmed)

            val response = Arguments.createMap().apply {
                putString("actionId", result.actionId)
                putString("actionType", result.actionType)
                putString("status", result.status)
                putString("message", result.message)

                val dataMap = Arguments.createMap()
                result.data.forEach { (key, value) ->
                    dataMap.putString(key, value)
                }
                putMap("data", dataMap)
            }

            promise.resolve(response)
        } catch (error: Exception) {
            promise.reject("NIRA_OPEN_CAMERA_ERROR", error)
        }
    }

    @ReactMethod
    fun setAlarm(
        hour: Int,
        minute: Int,
        label: String,
        actionId: String,
        confirmed: Boolean,
        promise: Promise
    ) {
        try {
            val result = NiraActionDispatcher(reactApplicationContext)
                .setAlarm(hour, minute, label, actionId, confirmed)

            val response = Arguments.createMap().apply {
                putString("actionId", result.actionId)
                putString("actionType", result.actionType)
                putString("status", result.status)
                putString("message", result.message)

                val dataMap = Arguments.createMap()
                result.data.forEach { (key, value) ->
                    dataMap.putString(key, value)
                }
                putMap("data", dataMap)
            }

            promise.resolve(response)
        } catch (error: Exception) {
            promise.reject("NIRA_SET_ALARM_ERROR", error)
        }
    }

    @ReactMethod
    fun setTimer(
        durationSeconds: Int,
        label: String,
        actionId: String,
        confirmed: Boolean,
        promise: Promise
    ) {
        try {
            val result = NiraActionDispatcher(reactApplicationContext)
                .setTimer(durationSeconds, label, actionId, confirmed)

            val response = Arguments.createMap().apply {
                putString("actionId", result.actionId)
                putString("actionType", result.actionType)
                putString("status", result.status)
                putString("message", result.message)

                val dataMap = Arguments.createMap()
                result.data.forEach { (key, value) ->
                    dataMap.putString(key, value)
                }
                putMap("data", dataMap)
            }

            promise.resolve(response)
        } catch (error: Exception) {
            promise.reject("NIRA_SET_TIMER_ERROR", error)
        }
    }

    @ReactMethod
    fun createReminder(
        title: String,
        description: String,
        startTimeMillis: Double,
        endTimeMillis: Double,
        actionId: String,
        confirmed: Boolean,
        promise: Promise
    ) {
        try {
            val result = NiraActionDispatcher(reactApplicationContext)
                .createReminder(
                    title,
                    description,
                    startTimeMillis.toLong(),
                    endTimeMillis.toLong(),
                    actionId,
                    confirmed
                )

            val response = Arguments.createMap().apply {
                putString("actionId", result.actionId)
                putString("actionType", result.actionType)
                putString("status", result.status)
                putString("message", result.message)

                val dataMap = Arguments.createMap()
                result.data.forEach { (key, value) ->
                    dataMap.putString(key, value)
                }
                putMap("data", dataMap)
            }

            promise.resolve(response)
        } catch (error: Exception) {
            promise.reject("NIRA_CREATE_REMINDER_ERROR", error)
        }
    }

    @ReactMethod
    fun openUrl(url: String, actionId: String, promise: Promise) {
        try {
            val result = NiraActionDispatcher(reactApplicationContext)
                .openUrl(url, actionId)

            val response = Arguments.createMap().apply {
                putString("actionId", result.actionId)
                putString("actionType", result.actionType)
                putString("status", result.status)
                putString("message", result.message)

                val dataMap = Arguments.createMap()
                result.data.forEach { (key, value) ->
                    dataMap.putString(key, value)
                }
                putMap("data", dataMap)
            }

            promise.resolve(response)
        } catch (error: Exception) {
            promise.reject("NIRA_OPEN_URL_ERROR", error)
        }
    }

    @ReactMethod
    fun webSearch(query: String, actionId: String, promise: Promise) {
        try {
            val result = NiraActionDispatcher(reactApplicationContext)
                .webSearch(query, actionId)

            val response = Arguments.createMap().apply {
                putString("actionId", result.actionId)
                putString("actionType", result.actionType)
                putString("status", result.status)
                putString("message", result.message)

                val dataMap = Arguments.createMap()
                result.data.forEach { (key, value) ->
                    dataMap.putString(key, value)
                }
                putMap("data", dataMap)
            }

            promise.resolve(response)
        } catch (error: Exception) {
            promise.reject("NIRA_WEB_SEARCH_ERROR", error)
        }
    }
    @ReactMethod
    fun getCurrentLocation(actionId: String, promise: Promise) {
        try {
            NiraActionDispatcher(reactApplicationContext)
                .getCurrentLocation(actionId) { result ->

                    val response = Arguments.createMap().apply {
                        putString("actionId", result.actionId)
                        putString("actionType", result.actionType)
                        putString("status", result.status)
                        putString("message", result.message)

                        val dataMap = Arguments.createMap()
                        result.data.forEach { (key, value) ->
                            dataMap.putString(key, value)
                        }
                        putMap("data", dataMap)
                    }

                    promise.resolve(response)
                }
        } catch (error: Exception) {
            promise.reject("NIRA_LOCATION_ERROR", error)
        }
    }

    @ReactMethod
    fun startNavigation(
        latitude: Double,
        longitude: Double,
        actionId: String,
        confirmed: Boolean,
        promise: Promise
    ) {
        try {
            val result = NiraActionDispatcher(reactApplicationContext)
                .startNavigation(
                    latitude,
                    longitude,
                    actionId,
                    confirmed
                )

            val response = Arguments.createMap().apply {
                putString("actionId", result.actionId)
                putString("actionType", result.actionType)
                putString("status", result.status)
                putString("message", result.message)

                val dataMap = Arguments.createMap()
                result.data.forEach { (key, value) ->
                    dataMap.putString(key, value)
                }
                putMap("data", dataMap)
            }

            promise.resolve(response)
        } catch (error: Exception) {
            promise.reject("NIRA_NAVIGATION_ERROR", error)
        }
    }

    @ReactMethod
    fun controlMedia(command: String, actionId: String, promise: Promise) {
        try {
            val result = NiraActionDispatcher(reactApplicationContext)
                .controlMedia(command, actionId)

            val response = Arguments.createMap().apply {
                putString("actionId", result.actionId)
                putString("actionType", result.actionType)
                putString("status", result.status)
                putString("message", result.message)

                val dataMap = Arguments.createMap()
                result.data.forEach { (key, value) ->
                    dataMap.putString(key, value)
                }
                putMap("data", dataMap)
            }

            promise.resolve(response)
        } catch (error: Exception) {
            promise.reject("NIRA_MEDIA_CONTROL_ERROR", error)
        }
    }

    @ReactMethod
    fun generateDeviceKeyPair(promise: Promise) {
        try {
            promise.resolve(NiraDeviceKeyManager.generateKeyPair())
        } catch (error: Exception) {
            promise.reject("NIRA_KEY_GENERATION_ERROR", error)
        }
    }

    @ReactMethod
    fun getDevicePublicKey(promise: Promise) {
        try {
            promise.resolve(NiraDeviceKeyManager.getPublicKey())
        } catch (error: Exception) {
            promise.reject("NIRA_PUBLIC_KEY_ERROR", error)
        }
    }

    @ReactMethod
    fun signDeviceChallenge(challenge: String, promise: Promise) {
        try {
            promise.resolve(NiraDeviceKeyManager.signChallenge(challenge))
        } catch (error: Exception) {
            promise.reject("NIRA_CHALLENGE_SIGN_ERROR", error)
        }
    }

    @ReactMethod
    fun hasDeviceKeyPair(promise: Promise) {
        try {
            promise.resolve(NiraDeviceKeyManager.hasKeyPair())
        } catch (error: Exception) {
            promise.reject("NIRA_KEY_CHECK_ERROR", error)
        }
    }

    @ReactMethod
    fun verifyDeviceChallenge(
        challenge: String,
        signature: String,
        promise: Promise
    ) {
        try {
            promise.resolve(
                NiraDeviceKeyManager.verifyChallenge(
                    challenge,
                    signature
                )
            )
        } catch (error: Exception) {
            promise.reject(
                "NIRA_CHALLENGE_VERIFY_ERROR",
                error
            )
        }
    }
}