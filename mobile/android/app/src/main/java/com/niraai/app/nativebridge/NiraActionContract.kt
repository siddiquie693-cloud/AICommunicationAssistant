
package com.niraai.app.nativebridge

/**
 * Standard action types supported by NIRA's Android layer.
 */
object NiraActionTypes {
    const val OPEN_APP = "OPEN_APP"
    const val OPEN_URL = "OPEN_URL"
    const val WEB_SEARCH = "WEB_SEARCH"
    const val OPEN_SETTINGS = "OPEN_SETTINGS"
    const val OPEN_MAPS = "OPEN_MAPS"
    const val GET_CURRENT_LOCATION = "GET_CURRENT_LOCATION"
    const val PLAN_ROUTE = "PLAN_ROUTE"
    const val START_NAVIGATION = "START_NAVIGATION"
    const val OPEN_CAMERA = "OPEN_CAMERA"
    const val SET_ALARM = "SET_ALARM"
    const val SET_TIMER = "SET_TIMER"
    const val CREATE_REMINDER = "CREATE_REMINDER"
    const val PLAY_MEDIA = "PLAY_MEDIA"
}

/**
 * Standard result statuses.
 */
object NiraActionStatus {
    const val SUCCESS = "SUCCESS"
    const val FAILED = "FAILED"
    const val UNSUPPORTED = "UNSUPPORTED"
    const val REQUIRES_PERMISSION = "REQUIRES_PERMISSION"
    const val REQUIRES_CONFIRMATION = "REQUIRES_CONFIRMATION"
}

/**
 * Standardized result returned by the Android action layer.
 */
data class NiraActionResult(
    val actionId: String,
    val actionType: String,
    val status: String,
    val message: String,
    val data: Map<String, String> = emptyMap()
)