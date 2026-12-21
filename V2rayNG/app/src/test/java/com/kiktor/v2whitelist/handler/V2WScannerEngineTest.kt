package com.kiktor.v2whitelist.handler

import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class V2WScannerEngineTest {

    @Test
    fun `only native services mode is trusted as target-service verification`() {
        assertTrue(V2WScannerEngine.isServiceVerifiedMarker("vless://host:443?security=tls&v2w_checked=services", true))
        assertTrue(V2WScannerEngine.isServiceVerifiedMarker("vless://host:443?v2w_checked=services#profile", true))
        assertFalse(V2WScannerEngine.isServiceVerifiedMarker("vless://host:443?v2w_checked=204", true))
        assertFalse(V2WScannerEngine.isServiceVerifiedMarker("vless://host:443?v2w_checked=endpoint", true))
        assertFalse(V2WScannerEngine.isServiceVerifiedMarker("vless://host:443?v2w_checked=services", false))
    }
}
