package com.niraai.app.nativebridge

import android.content.Context
import android.content.Intent

/**
 * Central entry point for NIRA Android action execution.
 */
class NiraActionDispatcher(
    private val context: Context
) {

    fun getSupportedActions(): List<String> {
        return listOf(
            NiraActionTypes.OPEN_APP,
            NiraActionTypes.OPEN_URL,
            NiraActionTypes.WEB_SEARCH,
            NiraActionTypes.OPEN_SETTINGS,
            NiraActionTypes.OPEN_MAPS,
            NiraActionTypes.OPEN_CAMERA,
            NiraActionTypes.SET_ALARM,
            NiraActionTypes.SET_TIMER,
            NiraActionTypes.CREATE_REMINDER,
            NiraActionTypes.PLAY_MEDIA
        )
    }

    fun isSupported(actionType: String): Boolean {
        return actionType in getSupportedActions()
    }

    fun openApp(packageName: String, actionId: String): NiraActionResult {
        if (packageName.isBlank()) {
            return NiraActionResult(
                actionId = actionId,
                actionType = NiraActionTypes.OPEN_APP,
                status = NiraActionStatus.FAILED,
                message = "Application package name is required."
            )
        }

        return try {
            val launchIntent = context.packageManager
                .getLaunchIntentForPackage(packageName)

            if (launchIntent == null) {
                return NiraActionResult(
                    actionId = actionId,
                    actionType = NiraActionTypes.OPEN_APP,
                    status = NiraActionStatus.UNSUPPORTED,
                    message = "Application not found or cannot be launched."
                )
            }

            launchIntent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
            context.startActivity(launchIntent)

            NiraActionResult(
                actionId = actionId,
                actionType = NiraActionTypes.OPEN_APP,
                status = NiraActionStatus.SUCCESS,
                message = "Application launch requested.",
                data = mapOf("packageName" to packageName)
            )
        } catch (error: Exception) {
            NiraActionResult(
                actionId = actionId,
                actionType = NiraActionTypes.OPEN_APP,
                status = NiraActionStatus.FAILED,
                message = error.message ?: "Unable to launch application."
            )
        }
    }
}