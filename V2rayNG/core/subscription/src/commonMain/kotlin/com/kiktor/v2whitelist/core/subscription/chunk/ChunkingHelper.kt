package com.kiktor.v2whitelist.core.subscription.chunk

import com.kiktor.v2whitelist.core.model.ProfileItem
import com.kiktor.v2whitelist.core.model.SubscriptionItem
import kotlin.math.roundToInt
import kotlin.random.Random

object ChunkingHelper {

    /**
     * Разбивает серверы на пропорциональные чанки согласно долям подписок (sharePercent).
     *
     * @param servers Список пар (GUID, ProfileItem).
     * @param subscriptions Карта подписок (GUID -> SubscriptionItem).
     * @param chunkSize Размер чанка (по умолчанию 96).
     * @param preset Стратегия распределения ("equal", "proportional", "inverse", "random").
     */
    fun buildProportionalChunks(
        servers: List<Pair<String, ProfileItem>>,
        subscriptions: Map<String, SubscriptionItem>,
        chunkSize: Int = 96,
        preset: String = "equal"
    ): List<List<Pair<String, ProfileItem>>> {
        if (servers.isEmpty()) return emptyList()
        val effectiveChunkSize = if (chunkSize > 0) chunkSize else 96

        if (preset == "random") {
            return servers.chunked(effectiveChunkSize)
        }

        // Группируем один раз и читаем элементы по индексам: removeAt(0) на больших
        // подписках сдвигал весь остаток списка для каждого сервера (квадратичная работа).
        val subGroups = servers.groupBy { it.second.subscriptionId }
        val positions = subGroups.keys.associateWith { 0 }.toMutableMap()

        fun hasRemaining(subId: String): Boolean =
            (positions[subId] ?: 0) < (subGroups[subId]?.size ?: 0)

        fun remainingCount(subId: String): Int =
            (subGroups[subId]?.size ?: 0) - (positions[subId] ?: 0)

        fun takeNext(subId: String): Pair<String, ProfileItem>? {
            val group = subGroups[subId] ?: return null
            val index = positions[subId] ?: 0
            if (index >= group.size) return null
            positions[subId] = index + 1
            return group[index]
        }

        val subShares = mutableMapOf<String, Double>()
        var remainingShare = 100.0
        val unassignedSubs = mutableListOf<String>()

        for (subId in subGroups.keys) {
            val share = subscriptions[subId]?.sharePercent
            if (share != null) {
                subShares[subId] = share.toDouble()
                remainingShare -= share
            } else {
                unassignedSubs.add(subId)
            }
        }

        val totalHardcoded = subShares.values.sum()
        if (totalHardcoded > 100.0) {
            val ratio = 100.0 / totalHardcoded
            for (key in subShares.keys.toList()) {
                subShares[key] = (subShares[key] ?: 0.0) * ratio
            }
            remainingShare = 0.0
        } else if (remainingShare < 0.0) {
            remainingShare = 0.0
        }

        if (unassignedSubs.isNotEmpty() && remainingShare > 0.0) {
            when (preset) {
                "proportional" -> {
                    val totalUnassignedServers = unassignedSubs.sumOf { subGroups[it]?.size ?: 0 }
                    for (subId in unassignedSubs) {
                        val count = subGroups[subId]?.size ?: 0
                        subShares[subId] = if (totalUnassignedServers > 0) {
                            (count.toDouble() / totalUnassignedServers) * remainingShare
                        } else 0.0
                    }
                }
                "inverse" -> {
                    val maxCount = unassignedSubs.maxOf { subGroups[it]?.size ?: 0 }
                    val inverseScores = unassignedSubs.associateWith { subId ->
                        maxCount - (subGroups[subId]?.size ?: 0) + 1.0
                    }
                    val sumInverse = inverseScores.values.sum()
                    if (sumInverse > 0.0) {
                        for (subId in unassignedSubs) {
                            subShares[subId] = (inverseScores[subId]!! / sumInverse) * remainingShare
                        }
                    }
                }
                else -> {
                    val sharePerSub = remainingShare / unassignedSubs.size
                    for (subId in unassignedSubs) {
                        subShares[subId] = sharePerSub
                    }
                }
            }
        }

        val chunks = mutableListOf<List<Pair<String, ProfileItem>>>()
        while (positions.keys.any { hasRemaining(it) }) {
            val currentChunk = mutableListOf<Pair<String, ProfileItem>>()
            val targetSizes = mutableMapOf<String, Int>()
            val activeSubs = positions.keys.filter { hasRemaining(it) }
            val activeSharesSum = activeSubs.sumOf { subShares[it] ?: 0.0 }.let {
                if (it > 0.0) it else 1.0
            }

            var remainingChunkSlots = effectiveChunkSize
            for (subId in activeSubs) {
                val share = subShares[subId] ?: 0.0
                val slots = ((share / activeSharesSum) * effectiveChunkSize)
                    .roundToInt()
                    .coerceIn(0, remainingChunkSlots)
                targetSizes[subId] = slots
                remainingChunkSlots -= slots
            }

            if (remainingChunkSlots > 0 && activeSubs.isNotEmpty()) {
                repeat(remainingChunkSlots) {
                    val subId = activeSubs[Random.nextInt(activeSubs.size)]
                    targetSizes[subId] = (targetSizes[subId] ?: 0) + 1
                }
            }

            var actuallyNeeded = effectiveChunkSize
            for (subId in activeSubs) {
                var quota = targetSizes[subId] ?: 0
                val available = remainingCount(subId)
                val toTake = minOf(quota, available)
                repeat(toTake) {
                    takeNext(subId)?.let(currentChunk::add)
                }
                actuallyNeeded -= toTake
            }

            while (actuallyNeeded > 0) {
                val activeList = positions.keys.filter { hasRemaining(it) }
                if (activeList.isEmpty()) break
                val subId = activeList[Random.nextInt(activeList.size)]
                val next = takeNext(subId) ?: continue
                currentChunk.add(next)
                actuallyNeeded--
            }

            if (currentChunk.isNotEmpty()) {
                chunks.add(currentChunk.shuffled())
            }
        }

        return chunks
    }
}
