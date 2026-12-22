package com.kiktor.v2whitelist.handler

import org.junit.Assert.assertEquals
import org.junit.Test

class NetworkManagerClassificationTest {

    @Test
    fun targetServicesOverrideGenericForeignHostFailure() {
        assertEquals(0, NetworkManager.classifyTargetServiceAccess(
            youtubeReachable = true,
            telegramReachable = true,
            domesticReachable = false
        ))
    }

    @Test
    fun domesticOnlyAccessIsWhitelistMode() {
        assertEquals(1, NetworkManager.classifyTargetServiceAccess(
            youtubeReachable = false,
            telegramReachable = false,
            domesticReachable = true
        ))
    }

    @Test
    fun noTargetOrDomesticAccessIsNoInternet() {
        assertEquals(2, NetworkManager.classifyTargetServiceAccess(
            youtubeReachable = false,
            telegramReachable = false,
            domesticReachable = false
        ))
    }

    @Test
    fun bothTargetServicesAreRequiredForFullAccess() {
        assertEquals(1, NetworkManager.classifyTargetServiceAccess(
            youtubeReachable = true,
            telegramReachable = false,
            domesticReachable = true
        ))
    }
}
