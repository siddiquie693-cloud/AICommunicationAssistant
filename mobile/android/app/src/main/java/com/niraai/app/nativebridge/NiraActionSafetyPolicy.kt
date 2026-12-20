package com.niraai.app.nativebridge

enum class NiraActionRisk {
    LOW,
    MEDIUM,
    HIGH,
    DENIED
}

data class NiraSafetyAssessment(
    val allowed: Boolean,
    val risk: NiraActionRisk,
    val requiresConfirmation: Boolean,
    val reason: String
)

class NiraActionSafetyPolicy {

    private val lowRiskActions = setOf(
        NiraActionTypes.OPEN_APP,
        NiraActionTypes.OPEN_URL,
        NiraActionTypes.WEB_SEARCH,
        NiraActionTypes.PLAY_MEDIA
    )

    private val mediumRiskActions = setOf(
        NiraActionTypes.START_NAVIGATION,
        NiraActionTypes.SET_ALARM,
        NiraActionTypes.SET_TIMER,
        NiraActionTypes.CREATE_REMINDER
    )

    fun assess(actionType: String): NiraSafetyAssessment {
        if (actionType.isBlank()) {
            return denied("Action type is missing.")
        }

        return when (actionType) {
            in lowRiskActions -> NiraSafetyAssessment(
                true,
                NiraActionRisk.LOW,
                false,
                "Low-risk action."
            )

            in mediumRiskActions -> NiraSafetyAssessment(
                true,
                NiraActionRisk.MEDIUM,
                true,
                "User confirmation is required."
            )

            NiraActionTypes.GET_CURRENT_LOCATION -> NiraSafetyAssessment(
                true,
                NiraActionRisk.MEDIUM,
                false,
                "Android location permission is required."
            )

            NiraActionTypes.OPEN_CAMERA -> NiraSafetyAssessment(
                true,
                NiraActionRisk.MEDIUM,
                true,
                "Camera launch requires explicit user initiation."
            )

            else -> denied("Unsupported action. Access denied.")
        }
    }

    private fun denied(reason: String) = NiraSafetyAssessment(
        allowed = false,
        risk = NiraActionRisk.DENIED,
        requiresConfirmation = false,
        reason = reason
    )
}