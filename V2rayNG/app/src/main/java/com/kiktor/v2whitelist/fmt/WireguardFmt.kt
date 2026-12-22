package com.kiktor.v2whitelist.fmt

import com.kiktor.v2whitelist.AppConfig
import com.kiktor.v2whitelist.AppConfig.WIREGUARD_LOCAL_ADDRESS_V4
import com.kiktor.v2whitelist.enums.EConfigType
import com.kiktor.v2whitelist.dto.ProfileItem
import com.kiktor.v2whitelist.dto.V2rayConfig.OutboundBean
import com.kiktor.v2whitelist.extension.idnHost
import com.kiktor.v2whitelist.extension.nullIfBlank
import com.kiktor.v2whitelist.extension.removeWhiteSpace
import com.kiktor.v2whitelist.handler.V2rayConfigManager
import com.kiktor.v2whitelist.util.Utils
import java.net.URI

object WireguardFmt : FmtBase() {

    private fun parseWarpReservedMetadata(key: String, rawValue: String): String? {
        val value = rawValue.trim()
        val bytes = when (key) {
            "reserved" ->
                value.split(",").mapNotNull { it.trim().toIntOrNull() }
            "cfclientiddec" -> {
                val parts = value.split(",").map { it.trim() }
                if (parts.size == 3) {
                    parts.mapNotNull { it.toIntOrNull() }
                } else {
                    val decimal = parts.singleOrNull()?.toLongOrNull() ?: return null
                    if (decimal !in 0..0xFFFFFFL) return null
                    listOf(
                        ((decimal shr 16) and 0xff).toInt(),
                        ((decimal shr 8) and 0xff).toInt(),
                        (decimal and 0xff).toInt()
                    )
                }
            }
            "cfclientidhex" -> {
                val hex = value.removePrefix("0x").removePrefix("0X").filterNot { it.isWhitespace() }
                if (hex.length < 6 || hex.length % 2 != 0) return null
                hex.chunked(2).mapNotNull { it.toIntOrNull(16) }.take(3)
            }
            "cfclientidb64", "clientid", "client_id" -> decodeBase64Prefix(value) ?: return null
            else -> return null
        }
        return bytes.takeIf { it.size == 3 && it.all { byte -> byte in 0..255 } }
            ?.joinToString(",")
    }

    /** Decode only the first three base64 bytes; no Android API dependency is needed. */
    private fun decodeBase64Prefix(value: String): List<Int>? {
        val alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/"
        var accumulator = 0
        var bitCount = 0
        val output = ArrayList<Int>(3)
        for (char in value) {
            if (char == '=') break
            val digit = when (char) {
                '-' -> 62
                '_' -> 63
                else -> alphabet.indexOf(char)
            }
            if (digit < 0) return null
            accumulator = (accumulator shl 6) or digit
            bitCount += 6
            if (bitCount >= 8) {
                bitCount -= 8
                output.add((accumulator shr bitCount) and 0xff)
                if (output.size == 3) return output
            }
        }
        return output.takeIf { it.size == 3 }
    }
    /**
     * Parses a URI string into a ProfileItem object.
     *
     * @param str the URI string to parse
     * @return the parsed ProfileItem object, or null if parsing fails
     */
    fun parse(str: String): ProfileItem? {
        val config = ProfileItem.create(EConfigType.WIREGUARD)

        val uri = URI(Utils.fixIllegalUrl(str))
        if (uri.rawQuery.isNullOrEmpty()) return null
        val queryParam = getQueryParam(uri)

        config.remarks = Utils.decodeURIComponent(uri.fragment.orEmpty()).let { it.ifEmpty { "none" } }
        config.server = uri.idnHost
        config.serverPort = uri.port.toString()

        config.secretKey = uri.userInfo.orEmpty()
        config.localAddress = queryParam["address"] ?: WIREGUARD_LOCAL_ADDRESS_V4
        config.publicKey = queryParam["publickey"].orEmpty()
        config.preSharedKey = queryParam["presharedkey"]?.nullIfBlank()
        config.mtu = Utils.parseInt(queryParam["mtu"] ?: AppConfig.WIREGUARD_LOCAL_MTU)
        config.reserved = queryParam["reserved"] ?: "0,0,0"
        config.wireguardKeepAlive = queryParam["keepalive"]?.toIntOrNull()?.coerceIn(0, 65535)
        config.awgJc = queryParam["jc"]?.toIntOrNull()
        config.awgJmin = queryParam["jmin"]?.toIntOrNull()
        config.awgJmax = queryParam["jmax"]?.toIntOrNull()
        config.awgS1 = queryParam["s1"]?.toIntOrNull()
        config.awgS2 = queryParam["s2"]?.toIntOrNull()
        config.awgS3 = queryParam["s3"]?.toIntOrNull()
        config.awgS4 = queryParam["s4"]?.toIntOrNull()
        config.awgH1 = queryParam["h1"]?.nullIfBlank()
        config.awgH2 = queryParam["h2"]?.nullIfBlank()
        config.awgH3 = queryParam["h3"]?.nullIfBlank()
        config.awgH4 = queryParam["h4"]?.nullIfBlank()
        config.awgI1 = queryParam["i1"]?.nullIfBlank()
        config.awgI2 = queryParam["i2"]?.nullIfBlank()
        config.awgI3 = queryParam["i3"]?.nullIfBlank()
        config.awgI4 = queryParam["i4"]?.nullIfBlank()
        config.awgI5 = queryParam["i5"]?.nullIfBlank()
        if (config.isAmneziaWg) {
            config.awgRawConfig = buildString {
                appendLine("[Interface]")
                appendLine("PrivateKey = ${config.secretKey.orEmpty()}")
                appendLine("Address = ${config.localAddress.orEmpty()}")
                config.mtu?.let { appendLine("MTU = $it") }
                config.awgJc?.let { appendLine("Jc = $it") }
                config.awgJmin?.let { appendLine("Jmin = $it") }
                config.awgJmax?.let { appendLine("Jmax = $it") }
                config.awgS1?.let { appendLine("S1 = $it") }
                config.awgS2?.let { appendLine("S2 = $it") }
                config.awgS3?.let { appendLine("S3 = $it") }
                config.awgS4?.let { appendLine("S4 = $it") }
                config.awgH1?.let { appendLine("H1 = $it") }
                config.awgH2?.let { appendLine("H2 = $it") }
                config.awgH3?.let { appendLine("H3 = $it") }
                config.awgH4?.let { appendLine("H4 = $it") }
                config.awgI1?.let { appendLine("I1 = $it") }
                config.awgI2?.let { appendLine("I2 = $it") }
                config.awgI3?.let { appendLine("I3 = $it") }
                config.awgI4?.let { appendLine("I4 = $it") }
                config.awgI5?.let { appendLine("I5 = $it") }
                appendLine()
                appendLine("[Peer]")
                appendLine("PublicKey = ${config.publicKey.orEmpty()}")
                config.preSharedKey?.let { appendLine("PresharedKey = $it") }
                val host = config.server.orEmpty()
                val endpoint = if (host.contains(':') && !host.startsWith("[")) "[$host]" else host
                appendLine("Endpoint = $endpoint:${config.serverPort.orEmpty()}")
                appendLine("AllowedIPs = 0.0.0.0/0, ::/0")
                appendLine("PersistentKeepalive = ${config.wireguardKeepAlive ?: 25}")
            }
        }

        return config
    }

    /**
     * Parses a Wireguard configuration file string into a ProfileItem object.
     *
     * @param str the Wireguard configuration file string to parse
     * @return the parsed ProfileItem object, or null if parsing fails
     */
    fun parseWireguardConfFile(str: String): ProfileItem? {
        val config = ProfileItem.create(EConfigType.WIREGUARD)

        val normalizedConfig = str.removePrefix("\uFEFF")
        val interfaceParams: MutableMap<String, String> = mutableMapOf()
        val peerParams: MutableMap<String, String> = mutableMapOf()

        var currentSection: String? = null

        normalizedConfig.lines().forEach { line ->
            val trimmedLine = line.trim()

            if (trimmedLine.isEmpty()) {
                return@forEach
            }
            if (trimmedLine.startsWith("#")) {
                // WARP generators often comment out Reserved/CFClientId metadata
                // because stock wg-quick cannot apply Cloudflare's routing tag.
                val metadata = trimmedLine.trimStart('#').trim()
                val metadataParts = metadata.split("=", limit = 2)
                if (metadataParts.size == 2) {
                    val metadataKey = metadataParts[0].trim().lowercase()
                    val parsedReserved = parseWarpReservedMetadata(metadataKey, metadataParts[1])
                    if (parsedReserved != null) {
                        if (metadataKey == "reserved" || peerParams["reserved"] == null) {
                            peerParams["reserved"] = parsedReserved
                        }
                    }
                }
                return@forEach
            }

            when {
                trimmedLine.startsWith("[Interface]", ignoreCase = true) -> currentSection = "Interface"
                trimmedLine.startsWith("[Peer]", ignoreCase = true) -> currentSection = "Peer"
                else -> {
                    if (currentSection != null) {
                        val parts = trimmedLine.split("=", limit = 2).map { it.trim() }
                        if (parts.size == 2) {
                            val key = parts[0].lowercase()
                            val value = parts[1]
                            when (currentSection) {
                                "Interface" -> interfaceParams[key] = value
                                "Peer" -> peerParams[key] = value
                            }
                        }
                    }
                }
            }
        }

        config.secretKey = interfaceParams["privatekey"].orEmpty()
        config.remarks = interfaceParams["name"]?.nullIfBlank()
            ?: "WireGuard " + System.currentTimeMillis().toString()
        config.localAddress = interfaceParams["address"] ?: WIREGUARD_LOCAL_ADDRESS_V4
        config.mtu = Utils.parseInt(interfaceParams["mtu"] ?: AppConfig.WIREGUARD_LOCAL_MTU)
        config.publicKey = peerParams["publickey"].orEmpty()
        config.preSharedKey = peerParams["presharedkey"]?.nullIfBlank()

        // Parse host:port and [IPv6]:port without truncating IPv6 endpoints.
        val endpoint = peerParams["endpoint"].orEmpty().trim()
        val endpointParts = when {
            endpoint.startsWith("[") -> {
                val closingBracket = endpoint.indexOf(']')
                if (closingBracket > 0 && endpoint.getOrNull(closingBracket + 1) == ':') {
                    endpoint.substring(1, closingBracket) to endpoint.substring(closingBracket + 2)
                } else null
            }
            else -> {
                val separator = endpoint.lastIndexOf(':')
                if (separator > 0 && separator < endpoint.lastIndex) {
                    endpoint.substring(0, separator) to endpoint.substring(separator + 1)
                } else null
            }
        }
        config.server = endpointParts?.first ?: endpoint
        config.serverPort = endpointParts?.second.orEmpty()
        config.reserved = peerParams["reserved"]?.let { raw ->
            val bytes = raw.split(",").mapNotNull { it.trim().toIntOrNull() }
            bytes.takeIf { it.size == 3 && it.all { value -> value in 0..255 } }
                ?.joinToString(",")
        } ?: "0,0,0"
        config.wireguardKeepAlive = peerParams["persistentkeepalive"]?.toIntOrNull()?.coerceIn(0, 65535)

        // Keep AWG parameters separate from Xray/WireGuard fields.
        config.awgJc = interfaceParams["jc"]?.toIntOrNull()
        config.awgJmin = interfaceParams["jmin"]?.toIntOrNull()
        config.awgJmax = interfaceParams["jmax"]?.toIntOrNull()
        config.awgS1 = interfaceParams["s1"]?.toIntOrNull()
        config.awgS2 = interfaceParams["s2"]?.toIntOrNull()
        config.awgS3 = interfaceParams["s3"]?.toIntOrNull()
        config.awgS4 = interfaceParams["s4"]?.toIntOrNull()
        config.awgH1 = interfaceParams["h1"]?.nullIfBlank()
        config.awgH2 = interfaceParams["h2"]?.nullIfBlank()
        config.awgH3 = interfaceParams["h3"]?.nullIfBlank()
        config.awgH4 = interfaceParams["h4"]?.nullIfBlank()
        config.awgI1 = interfaceParams["i1"]?.nullIfBlank()
        config.awgI2 = interfaceParams["i2"]?.nullIfBlank()
        config.awgI3 = interfaceParams["i3"]?.nullIfBlank()
        config.awgI4 = interfaceParams["i4"]?.nullIfBlank()
        config.awgI5 = interfaceParams["i5"]?.nullIfBlank()
        config.awgRawConfig = normalizedConfig.trim()

        return config
    }

    /**
     * Converts a ProfileItem object to an OutboundBean object.
     *
     * @param profileItem the ProfileItem object to convert
     * @return the converted OutboundBean object, or null if conversion fails
     */
    fun toOutbound(profileItem: ProfileItem): OutboundBean? {
        // Xray's WireGuard outbound does not implement the full AWG 1.x/2.x/3.x
        // obfuscation profile. AWG profiles must use AmneziaWgRuntime instead.
        if (profileItem.isAmneziaWg) return null

        val outboundBean = V2rayConfigManager.createInitOutbound(EConfigType.WIREGUARD)

        outboundBean?.settings?.let { wireguard ->
            wireguard.secretKey = profileItem.secretKey
            wireguard.address = (profileItem.localAddress ?: WIREGUARD_LOCAL_ADDRESS_V4).split(",")
            wireguard.peers?.firstOrNull()?.let { peer ->
                peer.publicKey = profileItem.publicKey.orEmpty()
                peer.preSharedKey = profileItem.preSharedKey?.nullIfBlank()
                peer.endpoint = Utils.getIpv6Address(profileItem.server) + ":${profileItem.serverPort}"
                peer.keepAlive = profileItem.wireguardKeepAlive ?: 0
            }
            wireguard.mtu = profileItem.mtu
            // Match the official AWG endpoint resolver's IPv4 preference to avoid
            // DNS64/IPv6-only endpoint selection on mobile carrier networks.
            wireguard.domainStrategy = "ForceIPv4"
            wireguard.reserved = profileItem.reserved?.takeIf { it.isNotBlank() }?.split(",")?.filter { it.isNotBlank() }?.map { it.trim().toInt() }
            val jc = profileItem.junkCount ?: 0
            val jmin = profileItem.junkMin ?: 0
            val jmax = profileItem.junkMax ?: 0
            if (jc > 0 && jmin > 0 && jmax >= jmin) {
                wireguard.junkCount = jc
                wireguard.junkMin = jmin
                wireguard.junkMax = jmax
            }
        }

        return outboundBean
    }

    /**
     * Converts a ProfileItem object to a URI string.
     *
     * @param config the ProfileItem object to convert
     * @return the converted URI string
     */
    fun toUri(config: ProfileItem): String {
        val dicQuery = HashMap<String, String>()

        dicQuery["publickey"] = config.publicKey.orEmpty()
        if (config.reserved != null) {
            dicQuery["reserved"] = config.reserved.removeWhiteSpace().orEmpty()
        }
        config.wireguardKeepAlive?.takeIf { it > 0 }?.let { dicQuery["keepalive"] = it.toString() }
        dicQuery["address"] = config.localAddress.removeWhiteSpace().orEmpty()
        if (config.mtu != null) {
            dicQuery["mtu"] = config.mtu.toString()
        }
        if (config.preSharedKey != null) {
            dicQuery["presharedkey"] = config.preSharedKey.removeWhiteSpace().orEmpty()
        }
        config.awgJc?.let { dicQuery["jc"] = it.toString() }
        config.awgJmin?.let { dicQuery["jmin"] = it.toString() }
        config.awgJmax?.let { dicQuery["jmax"] = it.toString() }
        config.awgS1?.let { dicQuery["s1"] = it.toString() }
        config.awgS2?.let { dicQuery["s2"] = it.toString() }
        config.awgS3?.let { dicQuery["s3"] = it.toString() }
        config.awgS4?.let { dicQuery["s4"] = it.toString() }
        config.awgH1?.let { dicQuery["h1"] = it.toString() }
        config.awgH2?.let { dicQuery["h2"] = it.toString() }
        config.awgH3?.let { dicQuery["h3"] = it.toString() }
        config.awgH4?.let { dicQuery["h4"] = it.toString() }
        config.awgI1?.let { dicQuery["i1"] = it }
        config.awgI2?.let { dicQuery["i2"] = it }
        config.awgI3?.let { dicQuery["i3"] = it }
        config.awgI4?.let { dicQuery["i4"] = it }
        config.awgI5?.let { dicQuery["i5"] = it }

        return toUri(config, config.secretKey, dicQuery)
    }
}
