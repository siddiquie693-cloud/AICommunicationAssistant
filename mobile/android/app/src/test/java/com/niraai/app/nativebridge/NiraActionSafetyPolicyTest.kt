package com.niraai.app.nativebridge

import org.junit.Assert.*
import org.junit.Test

class NiraActionSafetyPolicyTest {

    private val policy = NiraActionSafetyPolicy()

    @Test
    fun openAppIsLowRisk() {
        val result = policy.assess(NiraActionTypes.OPEN_APP)
        assertTrue(result.allowed)
        assertEquals(NiraActionRisk.LOW, result.risk)
        assertFalse(result.requiresConfirmation)
    }

    @Test
    fun openUrlIsLowRisk() {
        val result = policy.assess(NiraActionTypes.OPEN_URL)
        assertTrue(result.allowed)
        assertEquals(NiraActionRisk.LOW, result.risk)
    }

    @Test
    fun webSearchIsLowRisk() {
        val result = policy.assess(NiraActionTypes.WEB_SEARCH)
        assertTrue(result.allowed)
    }

    @Test
    fun mediaControlIsLowRisk() {
        val result = policy.assess(NiraActionTypes.PLAY_MEDIA)
        assertTrue(result.allowed)
    }

    @Test
    fun alarmRequiresConfirmation() {
        val result = policy.assess(NiraActionTypes.SET_ALARM)
        assertTrue(result.allowed)
        assertTrue(result.requiresConfirmation)
    }

    @Test
    fun timerRequiresConfirmation() {
        val result = policy.assess(NiraActionTypes.SET_TIMER)
        assertTrue(result.allowed)
        assertTrue(result.requiresConfirmation)
    }

    @Test
    fun reminderRequiresConfirmation() {
        val result = policy.assess(NiraActionTypes.CREATE_REMINDER)
        assertTrue(result.allowed)
        assertTrue(result.requiresConfirmation)
    }

    @Test
    fun navigationRequiresConfirmation() {
        val result = policy.assess(NiraActionTypes.START_NAVIGATION)
        assertTrue(result.allowed)
        assertTrue(result.requiresConfirmation)
    }

    @Test
    fun locationRequiresPermission() {
        val result = policy.assess(NiraActionTypes.GET_CURRENT_LOCATION)
        assertTrue(result.allowed)
        assertFalse(result.requiresConfirmation)
    }

    @Test
    fun cameraRequiresConfirmation() {
        val result = policy.assess(NiraActionTypes.OPEN_CAMERA)
        assertTrue(result.allowed)
        assertTrue(result.requiresConfirmation)
    }

    @Test
    fun unsupportedActionIsDenied() {
        val result = policy.assess("UNKNOWN_ACTION")
        assertFalse(result.allowed)
        assertEquals(NiraActionRisk.DENIED, result.risk)
    }

    @Test
    fun blankActionIsDenied() {
        val result = policy.assess("")
        assertFalse(result.allowed)
    }
}