package com.kiktor.v2whitelist.handler

import com.kiktor.v2whitelist.core.domain.failover.PhysicalNetworkState
import org.junit.Assert.assertEquals
import org.junit.Test

class SmartFailoverNetworkClassificationTest {

    @Test
    fun youtubeAndTelegramReachabilityMeansFullInternet() {
        assertEquals(
            PhysicalNetworkState.FULL_INTERNET,
            SmartFailoverManager.classifyPhysicalNetworkAccess(true, true, false)
        )
    }

    @Test
    fun oneReachableTargetStillAllowsFullServerScan() {
        assertEquals(
            PhysicalNetworkState.FULL_INTERNET,
            SmartFailoverManager.classifyPhysicalNetworkAccess(true, false, false)
        )
        assertEquals(
            PhysicalNetworkState.FULL_INTERNET,
            SmartFailoverManager.classifyPhysicalNetworkAccess(false, true, false)
        )
    }

    @Test
    fun domesticOnlyAccessMeansWhitelistMode() {
        assertEquals(
            PhysicalNetworkState.WHITELIST_ONLY,
            SmartFailoverManager.classifyPhysicalNetworkAccess(false, false, true)
        )
    }

    @Test
    fun noTargetOrDomesticAccessMeansNoInternet() {
        assertEquals(
            PhysicalNetworkState.NO_INTERNET,
            SmartFailoverManager.classifyPhysicalNetworkAccess(false, false, false)
        )
    }
}
