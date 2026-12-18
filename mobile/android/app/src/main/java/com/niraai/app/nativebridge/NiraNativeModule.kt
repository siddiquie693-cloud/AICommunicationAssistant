package com.niraai.app.nativebridge

import android.os.Build
import com.facebook.react.bridge.Promise
import com.facebook.react.bridge.ReactApplicationContext
import com.facebook.react.bridge.ReactContextBaseJavaModule
import com.facebook.react.bridge.ReactMethod
import com.facebook.react.bridge.Arguments

class NiraNativeModule(reactContext: ReactApplicationContext) : ReactContextBaseJavaModule(reactContext) {
    override fun getName(): String = "NiraNative"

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
}
