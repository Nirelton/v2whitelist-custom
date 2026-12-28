@file:JvmName("ModeSwitchHelperKt")

package com.vlessforu.vpn.ui.components

import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.weight
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp

private val selectorShape = RoundedCornerShape(14.dp)
private val trackColor = Color(0xFFEDEDF4)
private val selectedColor = Color(0xFF4F659D)
private val labelColor = Color(0xFF171821)
private val disabledColor = Color(0xFF9698A2)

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
    val labels = listOf("WARP", "BLACK", "WHITE", "AUTO")
    Row(
        modifier = modifier
            .width(248.dp)
            .height(34.dp)
            .clip(selectorShape)
            .background(trackColor)
    ) {
        labels.forEachIndexed { index, label ->
            val enabled = index != 0 || warpEnabled
            Box(
                modifier = Modifier
                    .weight(1f)
                    .fillMaxHeight()
                    .clip(selectorShape)
                    .background(if (modeIndex == index) selectedColor else Color.Transparent)
                    .clickable(enabled = enabled) { onModeSelected(index) },
                contentAlignment = Alignment.Center,
            ) {
                Text(
                    text = label,
                    color = when {\n                        !enabled -> disabledColor\n                        modeIndex == index -> Color.White\n                        else -> labelColor\n                    },
                    fontSize = 12.sp,
                    fontWeight = FontWeight.SemiBold,
                    textAlign = TextAlign.Center,
                    maxLines = 1,
                )
            }
        }
    }
}
