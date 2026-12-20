package com.niraai.app.nativebridge

import android.content.Context
import android.content.Intent
import android.net.Uri
import android.provider.MediaStore
import android.provider.AlarmClock
import android.provider.CalendarContract
import android.media.AudioManager
import android.view.KeyEvent

import android.Manifest
import android.content.pm.PackageManager
import android.location.Location
import androidx.core.content.ContextCompat
import com.google.android.gms.location.LocationServices
import com.google.android.gms.location.Priority
import com.google.android.gms.tasks.CancellationTokenSource

/**
 * Central entry point for NIRA Android action execution.
 */
class NiraActionDispatcher(
    private val context: Context
) {

    private val safetyPolicy = NiraActionSafetyPolicy()

    private fun checkSafety(actionType: String): NiraSafetyAssessment {
        return safetyPolicy.assess(actionType)
    }

    fun getSupportedActions(): List<String> {
        return listOf(
            NiraActionTypes.OPEN_APP,
            NiraActionTypes.OPEN_URL,
            NiraActionTypes.WEB_SEARCH,
            NiraActionTypes.GET_CURRENT_LOCATION,
            NiraActionTypes.START_NAVIGATION,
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

        val safety = checkSafety(NiraActionTypes.OPEN_APP)
        if (!safety.allowed) {
            return failure(
                actionId,
                NiraActionTypes.OPEN_APP,
                safety.reason
            )
        }

        if (packageName.isBlank()) {
            return failure(
                actionId,
                NiraActionTypes.OPEN_APP,
                "Application package name is required."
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
            failure(
                actionId,
                NiraActionTypes.OPEN_APP,
                error.message ?: "Unable to launch application."
            )
        }
    }

    fun openCamera(
        actionId: String,
        confirmed: Boolean = false
    ): NiraActionResult {

        val safety = checkSafety(NiraActionTypes.OPEN_CAMERA)

        if (!safety.allowed) {
            return failure(
                actionId,
                NiraActionTypes.OPEN_CAMERA,
                safety.reason
            )
        }

        if (safety.requiresConfirmation && !confirmed) {
            return NiraActionResult(
                actionId = actionId,
                actionType = NiraActionTypes.OPEN_CAMERA,
                status = NiraActionStatus.REQUIRES_CONFIRMATION,
                message = "User confirmation is required before opening the camera."
            )
        }

        return try {
            val cameraIntent = Intent(MediaStore.ACTION_IMAGE_CAPTURE).apply {
                addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
            }

            context.startActivity(cameraIntent)

            NiraActionResult(
                actionId = actionId,
                actionType = NiraActionTypes.OPEN_CAMERA,
                status = NiraActionStatus.SUCCESS,
                message = "Camera launch requested.",
                data = mapOf("intentAction" to MediaStore.ACTION_IMAGE_CAPTURE)
            )
        } catch (error: android.content.ActivityNotFoundException) {
            NiraActionResult(
                actionId = actionId,
                actionType = NiraActionTypes.OPEN_CAMERA,
                status = NiraActionStatus.UNSUPPORTED,
                message = "No camera application is available."
            )
        } catch (error: Exception) {
            failure(
                actionId,
                NiraActionTypes.OPEN_CAMERA,
                error.message ?: "Unable to open camera."
            )
        }
    }

    fun setAlarm(
        hour: Int,
        minute: Int,
        label: String,
        actionId: String,
        confirmed: Boolean = false
    ): NiraActionResult {

        val safety = checkSafety(NiraActionTypes.SET_ALARM)

        if (!safety.allowed) {
            return failure(
                actionId,
                NiraActionTypes.SET_ALARM,
                safety.reason
            )
        }

        if (hour !in 0..23 || minute !in 0..59) {
            return failure(
                actionId,
                NiraActionTypes.SET_ALARM,
                "Valid alarm hour and minute are required."
            )
        }

        if (safety.requiresConfirmation && !confirmed) {
            return NiraActionResult(
                actionId = actionId,
                actionType = NiraActionTypes.SET_ALARM,
                status = NiraActionStatus.REQUIRES_CONFIRMATION,
                message = "User confirmation is required before setting an alarm."
            )
        }

        return try {
            val intent = Intent(AlarmClock.ACTION_SET_ALARM).apply {
                putExtra(AlarmClock.EXTRA_HOUR, hour)
                putExtra(AlarmClock.EXTRA_MINUTES, minute)
                putExtra(AlarmClock.EXTRA_SKIP_UI, false)

                if (label.isNotBlank()) {
                    putExtra(AlarmClock.EXTRA_MESSAGE, label.trim())
                }

                addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
            }

            context.startActivity(intent)

            NiraActionResult(
                actionId = actionId,
                actionType = NiraActionTypes.SET_ALARM,
                status = NiraActionStatus.SUCCESS,
                message = "Alarm setup requested.",
                data = mapOf(
                    "hour" to hour.toString(),
                    "minute" to minute.toString(),
                    "label" to label.trim()
                )
            )
        } catch (error: android.content.ActivityNotFoundException) {
            NiraActionResult(
                actionId = actionId,
                actionType = NiraActionTypes.SET_ALARM,
                status = NiraActionStatus.UNSUPPORTED,
                message = "No alarm application is available."
            )
        } catch (error: Exception) {
            failure(
                actionId,
                NiraActionTypes.SET_ALARM,
                error.message ?: "Unable to set alarm."
            )
        }
    }

    fun setTimer(
        durationSeconds: Int,
        label: String,
        actionId: String,
        confirmed: Boolean = false
    ): NiraActionResult {

        val safety = checkSafety(NiraActionTypes.SET_TIMER)

        if (!safety.allowed) {
            return failure(
                actionId,
                NiraActionTypes.SET_TIMER,
                safety.reason
            )
        }

        if (durationSeconds <= 0) {
            return failure(
                actionId,
                NiraActionTypes.SET_TIMER,
                "Timer duration must be greater than zero."
            )
        }

        if (safety.requiresConfirmation && !confirmed) {
            return NiraActionResult(
                actionId = actionId,
                actionType = NiraActionTypes.SET_TIMER,
                status = NiraActionStatus.REQUIRES_CONFIRMATION,
                message = "User confirmation is required before starting a timer."
            )
        }

        return try {
            val intent = Intent(AlarmClock.ACTION_SET_TIMER).apply {
                putExtra(AlarmClock.EXTRA_LENGTH, durationSeconds)
                putExtra(AlarmClock.EXTRA_SKIP_UI, false)

                if (label.isNotBlank()) {
                    putExtra(AlarmClock.EXTRA_MESSAGE, label.trim())
                }

                addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
            }

            context.startActivity(intent)

            NiraActionResult(
                actionId = actionId,
                actionType = NiraActionTypes.SET_TIMER,
                status = NiraActionStatus.SUCCESS,
                message = "Timer setup requested.",
                data = mapOf(
                    "durationSeconds" to durationSeconds.toString(),
                    "label" to label.trim()
                )
            )
        } catch (error: android.content.ActivityNotFoundException) {
            NiraActionResult(
                actionId = actionId,
                actionType = NiraActionTypes.SET_TIMER,
                status = NiraActionStatus.UNSUPPORTED,
                message = "No timer application is available."
            )
        } catch (error: Exception) {
            failure(
                actionId,
                NiraActionTypes.SET_TIMER,
                error.message ?: "Unable to set timer."
            )
        }
    }

    fun createReminder(
        title: String,
        description: String,
        startTimeMillis: Long,
        endTimeMillis: Long,
        actionId: String,
        confirmed: Boolean = false
    ): NiraActionResult {

        val safety = checkSafety(NiraActionTypes.CREATE_REMINDER)

        if (!safety.allowed) {
            return failure(
                actionId,
                NiraActionTypes.CREATE_REMINDER,
                safety.reason
            )
        }

        if (title.isBlank()) {
            return failure(
                actionId,
                NiraActionTypes.CREATE_REMINDER,
                "Reminder title is required."
            )
        }

        if (startTimeMillis <= 0 || endTimeMillis <= startTimeMillis) {
            return failure(
                actionId,
                NiraActionTypes.CREATE_REMINDER,
                "A valid reminder date and time are required."
            )
        }

        if (safety.requiresConfirmation && !confirmed) {
            return NiraActionResult(
                actionId = actionId,
                actionType = NiraActionTypes.CREATE_REMINDER,
                status = NiraActionStatus.REQUIRES_CONFIRMATION,
                message = "User confirmation is required before creating a reminder."
            )
        }

        return try {
            val intent = Intent(Intent.ACTION_INSERT).apply {
                data = CalendarContract.Events.CONTENT_URI
                putExtra(CalendarContract.EXTRA_EVENT_BEGIN_TIME, startTimeMillis)
                putExtra(CalendarContract.EXTRA_EVENT_END_TIME, endTimeMillis)
                putExtra(CalendarContract.Events.TITLE, title.trim())

                if (description.isNotBlank()) {
                    putExtra(
                        CalendarContract.Events.DESCRIPTION,
                        description.trim()
                    )
                }

                addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
            }

            context.startActivity(intent)

            NiraActionResult(
                actionId = actionId,
                actionType = NiraActionTypes.CREATE_REMINDER,
                status = NiraActionStatus.SUCCESS,
                message = "Calendar reminder setup requested.",
                data = mapOf(
                    "title" to title.trim(),
                    "startTimeMillis" to startTimeMillis.toString(),
                    "endTimeMillis" to endTimeMillis.toString()
                )
            )
        } catch (error: android.content.ActivityNotFoundException) {
            NiraActionResult(
                actionId = actionId,
                actionType = NiraActionTypes.CREATE_REMINDER,
                status = NiraActionStatus.UNSUPPORTED,
                message = "No calendar application is available."
            )
        } catch (error: Exception) {
            failure(
                actionId,
                NiraActionTypes.CREATE_REMINDER,
                error.message ?: "Unable to create reminder."
            )
        }
    }

    fun openUrl(url: String, actionId: String): NiraActionResult {

        val safety = checkSafety(NiraActionTypes.OPEN_URL)
        if (!safety.allowed) {
            return failure(
                actionId,
                NiraActionTypes.OPEN_URL,
                safety.reason
            )
        }

        val uri = try {
            Uri.parse(url.trim())
        } catch (error: Exception) {
            null
        }

        if (
            uri == null ||
            uri.scheme?.lowercase() !in listOf("http", "https") ||
            uri.host.isNullOrBlank()
        ) {
            return failure(
                actionId,
                NiraActionTypes.OPEN_URL,
                "A valid HTTP or HTTPS URL is required."
            )
        }

        return try {
            val intent = Intent(Intent.ACTION_VIEW, uri).apply {
                addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
            }

            context.startActivity(intent)

            NiraActionResult(
                actionId = actionId,
                actionType = NiraActionTypes.OPEN_URL,
                status = NiraActionStatus.SUCCESS,
                message = "URL opening requested.",
                data = mapOf("url" to uri.toString())
            )
        } catch (error: Exception) {
            failure(
                actionId,
                NiraActionTypes.OPEN_URL,
                error.message ?: "Unable to open URL."
            )
        }
    }

    fun webSearch(query: String, actionId: String): NiraActionResult {

        val safety = checkSafety(NiraActionTypes.WEB_SEARCH)
        if (!safety.allowed) {
            return failure(
                actionId,
                NiraActionTypes.WEB_SEARCH,
                safety.reason
            )
        }

        if (query.isBlank()) {
            return failure(
                actionId,
                NiraActionTypes.WEB_SEARCH,
                "Search query is required."
            )
        }

        val searchUrl = Uri.parse(
            "https://www.google.com/search"
        ).buildUpon()
            .appendQueryParameter("q", query.trim())
            .build()

        return try {
            val intent = Intent(Intent.ACTION_VIEW, searchUrl).apply {
                addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
            }

            context.startActivity(intent)

            NiraActionResult(
                actionId = actionId,
                actionType = NiraActionTypes.WEB_SEARCH,
                status = NiraActionStatus.SUCCESS,
                message = "Web search opening requested.",
                data = mapOf("query" to query.trim())
            )
        } catch (error: Exception) {
            failure(
                actionId,
                NiraActionTypes.WEB_SEARCH,
                error.message ?: "Unable to perform web search."
            )
        }
    }

    fun getCurrentLocation(
        actionId: String,
        onResult: (NiraActionResult) -> Unit
    ) {

        val safety = checkSafety(NiraActionTypes.GET_CURRENT_LOCATION)
        if (!safety.allowed) {
            onResult(
                failure(
                    actionId,
                    NiraActionTypes.GET_CURRENT_LOCATION,
                    safety.reason
                )
            )
            return
        }

        val finePermission = ContextCompat.checkSelfPermission(
            context,
            Manifest.permission.ACCESS_FINE_LOCATION
        )

        val coarsePermission = ContextCompat.checkSelfPermission(
            context,
            Manifest.permission.ACCESS_COARSE_LOCATION
        )

        if (
            finePermission != PackageManager.PERMISSION_GRANTED &&
            coarsePermission != PackageManager.PERMISSION_GRANTED
        ) {
            onResult(
                NiraActionResult(
                    actionId = actionId,
                    actionType = NiraActionTypes.GET_CURRENT_LOCATION,
                    status = NiraActionStatus.REQUIRES_PERMISSION,
                    message = "Location permission is required."
                )
            )
            return
        }

        try {
            val locationClient =
                LocationServices.getFusedLocationProviderClient(context)

            locationClient.getCurrentLocation(
                Priority.PRIORITY_HIGH_ACCURACY,
                CancellationTokenSource().token
            ).addOnSuccessListener { location: Location? ->

                if (location == null) {
                    onResult(
                        failure(
                            actionId,
                            NiraActionTypes.GET_CURRENT_LOCATION,
                            "Unable to retrieve current location. Check GPS settings."
                        )
                    )
                    return@addOnSuccessListener
                }

                onResult(
                    NiraActionResult(
                        actionId = actionId,
                        actionType = NiraActionTypes.GET_CURRENT_LOCATION,
                        status = NiraActionStatus.SUCCESS,
                        message = "Current location retrieved.",
                        data = mapOf(
                            "latitude" to location.latitude.toString(),
                            "longitude" to location.longitude.toString(),
                            "accuracyMeters" to location.accuracy.toString(),
                            "timestamp" to location.time.toString()
                        )
                    )
                )
            }.addOnFailureListener { error ->
                onResult(
                    failure(
                        actionId,
                        NiraActionTypes.GET_CURRENT_LOCATION,
                        error.message ?: "Location retrieval failed."
                    )
                )
            }
        } catch (error: SecurityException) {
            onResult(
                NiraActionResult(
                    actionId = actionId,
                    actionType = NiraActionTypes.GET_CURRENT_LOCATION,
                    status = NiraActionStatus.REQUIRES_PERMISSION,
                    message = "Location permission is required."
                )
            )
        } catch (error: Exception) {
            onResult(
                failure(
                    actionId,
                    NiraActionTypes.GET_CURRENT_LOCATION,
                    error.message ?: "Unable to retrieve current location."
                )
            )
        }
    }

    fun controlMedia(command: String, actionId: String): NiraActionResult {

        val safety = checkSafety(NiraActionTypes.PLAY_MEDIA)
        if (!safety.allowed) {
            return failure(
                NiraActionTypes.PLAY_MEDIA,
                actionId,
                safety.reason
            )
        }

        val keyCode = when (command.trim().uppercase()) {
            "PLAY_PAUSE" -> KeyEvent.KEYCODE_MEDIA_PLAY_PAUSE
            "PLAY" -> KeyEvent.KEYCODE_MEDIA_PLAY
            "PAUSE" -> KeyEvent.KEYCODE_MEDIA_PAUSE
            "NEXT" -> KeyEvent.KEYCODE_MEDIA_NEXT
            "PREVIOUS" -> KeyEvent.KEYCODE_MEDIA_PREVIOUS
            else -> {
                return failure(
                    actionId,
                    NiraActionTypes.PLAY_MEDIA,
                    "Unsupported media command."
                )
            }
        }

        return try {
            val audioManager =
                context.getSystemService(Context.AUDIO_SERVICE) as AudioManager

            val downEvent = KeyEvent(
                KeyEvent.ACTION_DOWN,
                keyCode
            )
            val upEvent = KeyEvent(
                KeyEvent.ACTION_UP,
                keyCode
            )

            audioManager.dispatchMediaKeyEvent(downEvent)
            audioManager.dispatchMediaKeyEvent(upEvent)

            NiraActionResult(
                actionId = actionId,
                actionType = NiraActionTypes.PLAY_MEDIA,
                status = NiraActionStatus.SUCCESS,
                message = "Media command dispatched.",
                data = mapOf("command" to command.trim().uppercase())
            )
        } catch (error: Exception) {
            failure(
                actionId,
                NiraActionTypes.PLAY_MEDIA,
                error.message ?: "Unable to control media playback."
            )
        }
    }

    private fun failure(
        actionId: String,
        actionType: String,
        message: String
    ): NiraActionResult {
        return NiraActionResult(
            actionId = actionId,
            actionType = actionType,
            status = NiraActionStatus.FAILED,
            message = message
        )
    }

    fun startNavigation(
        latitude: Double,
        longitude: Double,
        actionId: String,
        confirmed: Boolean = false
    ): NiraActionResult {

        val safety = checkSafety(NiraActionTypes.START_NAVIGATION)

        if (!safety.allowed) {
            return failure(
                actionId,
                NiraActionTypes.START_NAVIGATION,
                safety.reason
            )
        }

        if (
            !latitude.isFinite() ||
            !longitude.isFinite() ||
            latitude !in -90.0..90.0 ||
            longitude !in -180.0..180.0
        ) {
            return failure(
                actionId,
                NiraActionTypes.START_NAVIGATION,
                "Valid destination coordinates are required."
            )
        }

        if (safety.requiresConfirmation && !confirmed) {
            return NiraActionResult(
                actionId = actionId,
                actionType = NiraActionTypes.START_NAVIGATION,
                status = NiraActionStatus.REQUIRES_CONFIRMATION,
                message = "User confirmation is required before starting navigation."
            )
        }

        return try {
            val navigationUri = Uri.parse(
                "google.navigation:q=$latitude,$longitude&mode=d"
            )

            val intent = Intent(Intent.ACTION_VIEW, navigationUri).apply {
                setPackage("com.google.android.apps.maps")
                addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
            }

            if (intent.resolveActivity(context.packageManager) == null) {
                val fallbackUri = Uri.parse(
                    "https://www.google.com/maps/dir/?api=1&destination=$latitude,$longitude&travelmode=driving"
                )

                val fallbackIntent = Intent(
                    Intent.ACTION_VIEW,
                    fallbackUri
                ).apply {
                    addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
                }

                context.startActivity(fallbackIntent)
            } else {
                context.startActivity(intent)
            }

            NiraActionResult(
                actionId = actionId,
                actionType = NiraActionTypes.START_NAVIGATION,
                status = NiraActionStatus.SUCCESS,
                message = "Navigation handoff requested.",
                data = mapOf(
                    "latitude" to latitude.toString(),
                    "longitude" to longitude.toString()
                )
            )
        } catch (error: Exception) {
            failure(
                actionId,
                NiraActionTypes.START_NAVIGATION,
                error.message ?: "Unable to start navigation."
            )
        }
    }
}