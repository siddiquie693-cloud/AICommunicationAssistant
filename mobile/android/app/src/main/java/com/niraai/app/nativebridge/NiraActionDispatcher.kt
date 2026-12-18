
package com.niraai.app.nativebridge

import android.content.Context

/**
 * Central entry point for NIRA Android action execution.
 * Individual action implementations will be added in later substeps.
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
}