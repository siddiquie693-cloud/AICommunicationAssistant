
package com.niraai.app.nativebridge

import android.content.Context
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import org.mockito.Mockito.mock

class NiraActionDispatcherTest {

    private lateinit var dispatcher: NiraActionDispatcher

    @Before
    fun setUp() {
        dispatcher = NiraActionDispatcher(mock(Context::class.java))
    }

    @Test
    fun blankPackageNameReturnsFailure() {
        val result = dispatcher.openApp("", "test-1")

        assertEquals(NiraActionStatus.FAILED, result.status)
        assertEquals("test-1", result.actionId)
    }

    @Test
    fun invalidAlarmTimeReturnsFailure() {
        val result = dispatcher.setAlarm(25, 70, "Test", "test-2")

        assertEquals(NiraActionStatus.FAILED, result.status)
        assertEquals(NiraActionTypes.SET_ALARM, result.actionType)
    }

    @Test
    fun zeroTimerDurationReturnsFailure() {
        val result = dispatcher.setTimer(0, "Test", "test-3")

        assertEquals(NiraActionStatus.FAILED, result.status)
    }

    @Test
    fun blankReminderTitleReturnsFailure() {
        val result = dispatcher.createReminder(
            "", "Description", 1000L, 2000L, "test-4"
        )

        assertEquals(NiraActionStatus.FAILED, result.status)
    }

    @Test
    fun invalidReminderTimeRangeReturnsFailure() {
        val result = dispatcher.createReminder(
            "Reminder", "", 2000L, 1000L, "test-5"
        )

        assertEquals(NiraActionStatus.FAILED, result.status)
    }

    @Test
    fun invalidUrlReturnsFailure() {
        val result = dispatcher.openUrl("javascript:alert(1)", "test-6")

        assertEquals(NiraActionStatus.FAILED, result.status)
        assertEquals(NiraActionTypes.OPEN_URL, result.actionType)
    }

    @Test
    fun blankSearchQueryReturnsFailure() {
        val result = dispatcher.webSearch("   ", "test-7")

        assertEquals(NiraActionStatus.FAILED, result.status)
    }

    @Test
    fun unsupportedMediaCommandReturnsFailure() {
        val result = dispatcher.controlMedia("STOP_NOW", "test-8")

        assertEquals(NiraActionStatus.FAILED, result.status)
    }

    @Test
    fun invalidNavigationCoordinatesReturnFailure() {
        val result = dispatcher.startNavigation(100.0, 200.0, "test-9")

        assertEquals(NiraActionStatus.FAILED, result.status)
        assertEquals(NiraActionTypes.START_NAVIGATION, result.actionType)
    }

    @Test
    fun supportedActionRegistryContainsExpectedActions() {
        val actions = dispatcher.getSupportedActions()

        assertTrue(actions.contains(NiraActionTypes.OPEN_APP))
        assertTrue(actions.contains(NiraActionTypes.OPEN_CAMERA))
        assertTrue(actions.contains(NiraActionTypes.PLAY_MEDIA))
    }

    @Test
    fun unknownActionIsNotSupported() {
        assertFalse(dispatcher.isSupported("UNKNOWN_ACTION"))
    }

    @Test
    fun settingsActionIsNotAdvertisedAsSupported() {
        assertFalse(
            dispatcher.getSupportedActions().contains(NiraActionTypes.OPEN_SETTINGS)
        )
    }

    @Test
    fun routePlanningIsNotAdvertisedAsNativeAction() {
        assertFalse(
            dispatcher.getSupportedActions().contains(NiraActionTypes.PLAN_ROUTE)
        )
    }
}