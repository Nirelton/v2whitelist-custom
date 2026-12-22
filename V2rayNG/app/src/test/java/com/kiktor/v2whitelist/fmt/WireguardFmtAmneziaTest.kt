package com.kiktor.v2whitelist.fmt

import com.kiktor.v2whitelist.handler.AmneziaWgRuntime
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Test

class WireguardFmtAmneziaTest {

    @Test
    fun plainWarpConfUsesWireguardOutboundAndPreservesCloudflareReservedBytes() {
        val config = WireguardFmt.parseWireguardConfFile(
            """
            [Interface]
            PrivateKey = AQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQE=
            Address = 172.16.0.2/32
            DNS = 1.1.1.1
            MTU = 1280

            [Peer]
            PublicKey = AgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgI=
            Endpoint = engage.cloudflareclient.com:2408
            AllowedIPs = 0.0.0.0/0, ::/0
            PersistentKeepalive = 25
            # Reserved = 168, 26, 21
            """.trimIndent()
        )

        assertNotNull(config)
        assertEquals(false, config?.isAmneziaWg)
        assertEquals("168,26,21", config?.reserved)
        assertEquals(25, config?.wireguardKeepAlive)
        val outbound = config?.let { WireguardFmt.toOutbound(it) }
        assertNotNull(outbound)
        assertEquals(listOf(168, 26, 21), outbound?.settings?.reserved)
        assertEquals("ForceIPv4", outbound?.settings?.domainStrategy)
        assertEquals(25, outbound?.settings?.peers?.firstOrNull()?.keepAlive)
        assertEquals(true, config?.awgRawConfig?.contains("Endpoint = engage.cloudflareclient.com:2408"))
    }

    @Test
    fun extractsCloudflareClientIdFromCommentedBase64Metadata() {
        val config = WireguardFmt.parseWireguardConfFile(
            """
            [Interface]
            PrivateKey = AQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQE=
            Address = 172.16.0.2/32
            #CFClientIdB64 = qBoV

            [Peer]
            PublicKey = AgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgI=
            Endpoint = engage.cloudflareclient.com:2408
            AllowedIPs = 0.0.0.0/0, ::/0
            """.trimIndent()
        )

        assertEquals("168,26,21", config?.reserved)
        assertEquals(false, config?.isAmneziaWg)
        assertEquals(listOf(168, 26, 21), config?.let { WireguardFmt.toOutbound(it) }?.settings?.reserved)
    }

    @Test
    fun extractsCloudflareClientIdFromCommentedDecimalMetadata() {
        val config = WireguardFmt.parseWireguardConfFile(
            """
            [Interface]
            PrivateKey = AQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQE=
            Address = 172.16.0.2/32
            # CFClientIdDec = 11016725

            [Peer]
            PublicKey = AgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgI=
            Endpoint = engage.cloudflareclient.com:2408
            AllowedIPs = 0.0.0.0/0, ::/0
            """.trimIndent()
        )

        assertEquals("168,26,21", config?.reserved)
    }

    @Test
    fun nonZeroWarpReservedBytesRouteEvenAwgMarkedConfThroughXrayWireguard() {
        val config = WireguardFmt.parseWireguardConfFile(
            """
            [Interface]
            PrivateKey = AQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQE=
            Address = 172.16.0.2/32
            Jc = 4
            Jmin = 40
            Jmax = 70

            [Peer]
            PublicKey = AgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgI=
            Endpoint = engage.cloudflareclient.com:2408
            AllowedIPs = 0.0.0.0/0, ::/0
            Reserved = 168, 26, 21
            """.trimIndent()
        )

        assertEquals(false, config?.isAmneziaWg)
        val outbound = config?.let { WireguardFmt.toOutbound(it) }
        assertNotNull(outbound)
        assertEquals(listOf(168, 26, 21), outbound?.settings?.reserved)
    }

    @Test
    fun cloudflareWarpEndpointNeverUsesAmneziaObfuscationEngine() {
        val config = WireguardFmt.parseWireguardConfFile(
            """
            [Interface]
            PrivateKey = AQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQE=
            Address = 172.16.0.2/32
            Jc = 4
            Jmin = 40
            Jmax = 70

            [Peer]
            PublicKey = bmXOC+F1FxEMF9dyiK2H5/1SUtzH0JuVo51h2wPfgyo=
            Endpoint = engage.cloudflareclient.com:2408
            AllowedIPs = 0.0.0.0/0, ::/0
            """.trimIndent()
        )

        assertEquals(false, config?.isAmneziaWg)
        assertNotNull(config?.let { WireguardFmt.toOutbound(it) })
    }

    @Test
    fun parsesAmneziaParametersAndIpv4Endpoint() {
        val config = WireguardFmt.parseWireguardConfFile(
            """
            [Interface]
            PrivateKey = private-key
            Address = 10.0.0.2/32
            Jc = 4
            Jmin = 40
            Jmax = 70
            S1 = 1
            S2 = 2
            H1 = 0x1234abcd
            I1 = abcd
            I3 = efgh
            I4 = ijkl
            I5 = mnop

            [Peer]
            PublicKey = public-key
            Endpoint = example.org:51820
            AllowedIPs = 0.0.0.0/0
            """.trimIndent()
        )

        assertNotNull(config)
        assertEquals("example.org", config?.server)
        assertEquals("51820", config?.serverPort)
        assertEquals(4, config?.awgJc)
        assertEquals(40, config?.awgJmin)
        assertEquals(70, config?.awgJmax)
        assertEquals(1, config?.awgS1)
        assertEquals(2, config?.awgS2)
        assertEquals("0x1234abcd", config?.awgH1)
        assertEquals("abcd", config?.awgI1)
        assertEquals("efgh", config?.awgI3)
        assertEquals("ijkl", config?.awgI4)
        assertEquals("mnop", config?.awgI5)
        assertEquals(true, config?.isAmneziaWg)
        assertEquals(true, config?.awgRawConfig?.contains("AllowedIPs = 0.0.0.0/0"))
        assertEquals(null, config?.let { WireguardFmt.toOutbound(it) })
    }

    @Test
    fun recognizesNewerAwgOnlyKeysFromRawConfig() {
        val config = WireguardFmt.parseWireguardConfFile(
            """
            # generated by a newer AmneziaWG client
            [Interface]
            PrivateKey = private-key
            Address = 10.0.0.2/32
            HeaderProtectionKey = opaque-value

            [Peer]
            PublicKey = public-key
            Endpoint = example.org:51820
            AllowedIPs = 0.0.0.0/0
            """.trimIndent()
        )

        assertEquals(true, config?.isAmneziaWg)
    }

    @Test
    fun officialRuntimeParserAcceptsAmneziaConfig() {
        val privateKey = "AQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQE="
        val publicKey = "AgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgI="
        val raw = """
            [Interface]
            PrivateKey = $privateKey
            Address = 10.0.0.2/32
            DNS = 1.1.1.1
            Jc = 4
            Jmin = 40
            Jmax = 70
            S1 = 1
            H1 = 1234567890

            [Peer]
            PublicKey = $publicKey
            Endpoint = 192.0.2.1:51820
            AllowedIPs = 0.0.0.0/0, ::/0
            PersistentKeepalive = 25
        """.trimIndent()

        val config = AmneziaWgRuntime.parseConfig(raw)
        assertEquals(1, config.getPeers().size)
        assertEquals(1, config.getInterface().getAddresses().size)
        assertEquals(1, config.getInterface().getDnsServers().size)
    }

    @Test
    fun reconstructsNativeConfigFromAmneziaShareUri() {
        val config = WireguardFmt.parse(
            "wireguard://private-key@example.org:51820?publickey=public-key&address=10.0.0.2%2F32&jc=4&jmin=40&jmax=70&s1=1&h1=1234567890&i1=abcd"
        )

        assertNotNull(config)
        assertEquals(true, config?.isAmneziaWg)
        assertEquals(true, config?.awgRawConfig?.contains("Jc = 4"))
        assertEquals(true, config?.awgRawConfig?.contains("AllowedIPs = 0.0.0.0/0, ::/0"))
    }

    @Test
    fun parsesBracketedIpv6Endpoint() {
        val config = WireguardFmt.parseWireguardConfFile(
            """
            [Interface]
            PrivateKey = private-key
            Address = 10.0.0.2/32

            [Peer]
            PublicKey = public-key
            Endpoint = [2001:db8::1]:51820
            """.trimIndent()
        )

        assertEquals("2001:db8::1", config?.server)
        assertEquals("51820", config?.serverPort)
    }
}
