@file:JvmName("ModeSwitchHelperKt")

package com.vlessforu.vpn.ui.components

import androidx.compose.foundation.gestures.detectTapGestures
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.layout.Layout
import androidx.compose.ui.unit.Constraints
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.Modifier
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.input.pointer.PointerInputEventHandler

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
    val selectedText = Color(0xFF00D6C9)
    val idleText = Color(0xFFE2E1E8)
    val disabledText = Color(0xFF777680)
    Layout(
        modifier = modifier,
        content = {
            selectorLabels.forEachIndexed { index, label ->
            val enabled = index != 0 || warpEnabled
            val selected = modeIndex == index
            Text(
                text = label,
                modifier = Modifier.pointerInput(
                    index * 2 + if (enabled) 1 else 0,
                    PointerInputEventHandler {
                        detectTapGestures { if (enabled) onModeSelected(index) }
                    },
                ),
                color = when {
                    !enabled -> disabledText
                    selected -> selectedText
                    else -> idleText
                },
                maxLines = 1,
            )
            }
        },
    ) { measurables, constraints ->
        val width = constraints.maxWidth
        val height = constraints.maxHeight
        val baseWidth = width / selectorLabels.size
        val placeables = measurables.mapIndexed { index, measurable ->
            val childWidth = if (index == selectorLabels.lastIndex) width - baseWidth * index else baseWidth
            measurable.measure(
                Constraints(
                    minWidth = 0,
                    maxWidth = childWidth,
                    minHeight = 0,
                    maxHeight = height,
                )
            )
        }
        layout(width, height) {
            placeables.forEachIndexed { index, placeable ->
                val cellWidth = if (index == selectorLabels.lastIndex) width - baseWidth * index else baseWidth
                placeable.place(baseWidth * index + (cellWidth - placeable.width) / 2, (height - placeable.height) / 2)
            }
        }
    }
}
