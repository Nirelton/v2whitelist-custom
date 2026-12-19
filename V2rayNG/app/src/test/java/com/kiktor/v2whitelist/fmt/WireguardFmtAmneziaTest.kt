package com.kiktor.v2whitelist.fmt

import com.kiktor.v2whitelist.handler.AmneziaWgRuntime
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Test

class WireguardFmtAmneziaTest {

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
            H1 = 1234567890
            I1 = abcd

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
        assertEquals(1234567890L, config?.awgH1)
        assertEquals("abcd", config?.awgI1)
        assertEquals(true, config?.isAmneziaWg)
        assertEquals(true, config?.awgRawConfig?.contains("AllowedIPs = 0.0.0.0/0"))
        assertEquals(null, config?.let { WireguardFmt.toOutbound(it) })
    }

    @Test
    fun officialRuntimeParserAcceptsAmneziaConfig() {
        val privateKey = "AQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQE="\n        val publicKey = "AgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgI="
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
