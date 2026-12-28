@file:JvmName("ModeSwitchHelperKt")

package com.vlessforu.vpn.ui.components

import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Box
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.layout.Layout
import androidx.compose.ui.unit.Constraints
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign

private val selectorLabels = listOf("WARP", "BLACK", "WHITE", "AUTO")

/**
 * A single four-segment selector. The parent supplies the persisted mode and
 * the callback; this composable owns no duplicate selection state.
 */
@Composable
fun FourModeSwitchContent(
    modeIndex: Int,
    warpEnabled: Boolean,
    onModeSelected: (Int) -> Unit,
    modifier: Modifier,
) {
    // Avoid theme API references that are stripped from the target APK.
    val selectedBackground = Color(0xFF00D6C9)
    val idleBackground = Color(0xFF292832)
    val selectedText = Color(0xFF101014)
    val idleText = Color(0xFFE2E1E8)
    val disabledText = Color(0xFF777680)
    Layout(
        modifier = modifier,
        content = {
            selectorLabels.forEachIndexed { index, label ->
            val enabled = index != 0 || warpEnabled
            val selected = modeIndex == index
            Box(
                modifier = Modifier
                    .background(
                        if (selected) selectedBackground else idleBackground
                    )
                    .clickable(enabled = enabled) { onModeSelected(index) },
                contentAlignment = Alignment.Center,
            ) {
                Text(
                    text = label,
                    color = when {
                        !enabled -> disabledText
                        selected -> selectedText
                        else -> idleText
                    },
                    fontWeight = FontWeight.SemiBold,
                    textAlign = TextAlign.Center,
                    maxLines = 1,
                )
            }
            }
        },
    ) { measurables, constraints ->
        val width = constraints.maxWidth
        val height = constraints.maxHeight
        val baseWidth = width / selectorLabels.size
        val placeables = measurables.mapIndexed { index, measurable ->
            val childWidth = if (index == selectorLabels.lastIndex) width - baseWidth * index else baseWidth
            measurable.measure(Constraints.fixed(childWidth, height))
        }
        layout(width, height) {
            placeables.forEachIndexed { index, placeable ->
                placeable.place(baseWidth * index, 0)
            }
        }
    }
}
