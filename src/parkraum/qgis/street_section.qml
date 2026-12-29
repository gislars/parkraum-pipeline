<!DOCTYPE qgis PUBLIC 'http://mrcc.com/qgis.dtd' 'SYSTEM'>
<qgis version="3.28" styleCategories="Symbology|Rendering" hasScaleBasedVisibilityFlag="0">
  <renderer-v2 type="RuleRenderer" symbollevels="0" enableorderby="0" forceraster="0">
    <rules key="root">
      <rule key="rule0" label="unter 15 je 100 m Straße" filter="coalesce(&quot;coverage_percent&quot; &lt; 50, false) = false and &quot;capacity&quot; &gt; 0 and &quot;capacity_per_100_m&quot; &gt;= 0 and &quot;capacity_per_100_m&quot; &lt; 15" symbol="0"/>
      <rule key="rule1" label="15 bis unter 25 je 100 m Straße" filter="coalesce(&quot;coverage_percent&quot; &lt; 50, false) = false and &quot;capacity&quot; &gt; 0 and &quot;capacity_per_100_m&quot; &gt;= 15 and &quot;capacity_per_100_m&quot; &lt; 25" symbol="1"/>
      <rule key="rule2" label="25 bis unter 35 je 100 m Straße" filter="coalesce(&quot;coverage_percent&quot; &lt; 50, false) = false and &quot;capacity&quot; &gt; 0 and &quot;capacity_per_100_m&quot; &gt;= 25 and &quot;capacity_per_100_m&quot; &lt; 35" symbol="2"/>
      <rule key="rule3" label="ab 35 je 100 m Straße" filter="coalesce(&quot;coverage_percent&quot; &lt; 50, false) = false and &quot;capacity&quot; &gt; 0 and &quot;capacity_per_100_m&quot; &gt;= 35" symbol="3"/>
      <rule key="rule4" label="keine Stellplätze" filter="coalesce(&quot;coverage_percent&quot; &lt; 50, false) = false and &quot;capacity&quot; = 0" symbol="4"/>
      <rule key="rule5" label="Parken überwiegend nicht erfasst" filter="&quot;coverage_percent&quot; &lt; 50" symbol="5"/>
    </rules>
    <symbols>
      <symbol name="0" type="line" alpha="1" clip_to_extent="1" force_rhr="0">
        <layer class="SimpleLine" enabled="1" pass="0" locked="0">
          <Option type="Map">
            <Option name="line_color" value="{dark}" type="QString"/>
            <Option name="line_width" value="4.5" type="QString"/>
            <Option name="line_width_unit" value="RenderMetersInMapUnits" type="QString"/>
            <Option name="width_map_unit_scale" value="3x:0,0,1,0.35,1,1.50" type="QString"/>
            <Option name="line_style" value="solid" type="QString"/>
            <Option name="capstyle" value="flat" type="QString"/>
            <Option name="joinstyle" value="round" type="QString"/>
          </Option>
        </layer>
        <layer class="SimpleLine" enabled="1" pass="0" locked="0">
          <Option type="Map">
            <Option name="line_color" value="{scale_0}" type="QString"/>
            <Option name="line_width" value="2.7" type="QString"/>
            <Option name="line_width_unit" value="RenderMetersInMapUnits" type="QString"/>
            <Option name="width_map_unit_scale" value="3x:0,0,1,0.21,1,0.90" type="QString"/>
            <Option name="line_style" value="solid" type="QString"/>
            <Option name="capstyle" value="flat" type="QString"/>
            <Option name="joinstyle" value="round" type="QString"/>
          </Option>
        </layer>
      </symbol>
      <symbol name="1" type="line" alpha="1" clip_to_extent="1" force_rhr="0">
        <layer class="SimpleLine" enabled="1" pass="0" locked="0">
          <Option type="Map">
            <Option name="line_color" value="{dark}" type="QString"/>
            <Option name="line_width" value="6.3" type="QString"/>
            <Option name="line_width_unit" value="RenderMetersInMapUnits" type="QString"/>
            <Option name="width_map_unit_scale" value="3x:0,0,1,0.49,1,2.10" type="QString"/>
            <Option name="line_style" value="solid" type="QString"/>
            <Option name="capstyle" value="flat" type="QString"/>
            <Option name="joinstyle" value="round" type="QString"/>
          </Option>
        </layer>
        <layer class="SimpleLine" enabled="1" pass="0" locked="0">
          <Option type="Map">
            <Option name="line_color" value="{scale_2}" type="QString"/>
            <Option name="line_width" value="4.5" type="QString"/>
            <Option name="line_width_unit" value="RenderMetersInMapUnits" type="QString"/>
            <Option name="width_map_unit_scale" value="3x:0,0,1,0.35,1,1.50" type="QString"/>
            <Option name="line_style" value="solid" type="QString"/>
            <Option name="capstyle" value="flat" type="QString"/>
            <Option name="joinstyle" value="round" type="QString"/>
          </Option>
        </layer>
      </symbol>
      <symbol name="2" type="line" alpha="1" clip_to_extent="1" force_rhr="0">
        <layer class="SimpleLine" enabled="1" pass="0" locked="0">
          <Option type="Map">
            <Option name="line_color" value="{dark}" type="QString"/>
            <Option name="line_width" value="8.55" type="QString"/>
            <Option name="line_width_unit" value="RenderMetersInMapUnits" type="QString"/>
            <Option name="width_map_unit_scale" value="3x:0,0,1,0.67,1,2.85" type="QString"/>
            <Option name="line_style" value="solid" type="QString"/>
            <Option name="capstyle" value="flat" type="QString"/>
            <Option name="joinstyle" value="round" type="QString"/>
          </Option>
        </layer>
        <layer class="SimpleLine" enabled="1" pass="0" locked="0">
          <Option type="Map">
            <Option name="line_color" value="{scale_3}" type="QString"/>
            <Option name="line_width" value="6.75" type="QString"/>
            <Option name="line_width_unit" value="RenderMetersInMapUnits" type="QString"/>
            <Option name="width_map_unit_scale" value="3x:0,0,1,0.53,1,2.25" type="QString"/>
            <Option name="line_style" value="solid" type="QString"/>
            <Option name="capstyle" value="flat" type="QString"/>
            <Option name="joinstyle" value="round" type="QString"/>
          </Option>
        </layer>
      </symbol>
      <symbol name="3" type="line" alpha="1" clip_to_extent="1" force_rhr="0">
        <layer class="SimpleLine" enabled="1" pass="0" locked="0">
          <Option type="Map">
            <Option name="line_color" value="{dark}" type="QString"/>
            <Option name="line_width" value="10.8" type="QString"/>
            <Option name="line_width_unit" value="RenderMetersInMapUnits" type="QString"/>
            <Option name="width_map_unit_scale" value="3x:0,0,1,0.84,1,3.60" type="QString"/>
            <Option name="line_style" value="solid" type="QString"/>
            <Option name="capstyle" value="flat" type="QString"/>
            <Option name="joinstyle" value="round" type="QString"/>
          </Option>
        </layer>
        <layer class="SimpleLine" enabled="1" pass="0" locked="0">
          <Option type="Map">
            <Option name="line_color" value="{scale_4}" type="QString"/>
            <Option name="line_width" value="9.0" type="QString"/>
            <Option name="line_width_unit" value="RenderMetersInMapUnits" type="QString"/>
            <Option name="width_map_unit_scale" value="3x:0,0,1,0.70,1,3.00" type="QString"/>
            <Option name="line_style" value="solid" type="QString"/>
            <Option name="capstyle" value="flat" type="QString"/>
            <Option name="joinstyle" value="round" type="QString"/>
          </Option>
        </layer>
      </symbol>
      <symbol name="4" type="line" alpha="1" clip_to_extent="1" force_rhr="0">
        <layer class="SimpleLine" enabled="1" pass="0" locked="0">
          <Option type="Map">
            <Option name="line_color" value="{dark}" type="QString"/>
            <Option name="line_width" value="1.8" type="QString"/>
            <Option name="line_width_unit" value="RenderMetersInMapUnits" type="QString"/>
            <Option name="width_map_unit_scale" value="3x:0,0,1,0.14,1,0.60" type="QString"/>
            <Option name="line_style" value="solid" type="QString"/>
            <Option name="capstyle" value="flat" type="QString"/>
            <Option name="joinstyle" value="round" type="QString"/>
            <Option name="use_custom_dash" value="1" type="QString"/>
            <Option name="customdash" value="2;1.2" type="QString"/>
            <Option name="customdash_unit" value="MM" type="QString"/>
          </Option>
        </layer>
      </symbol>
      <symbol name="5" type="line" alpha="1" clip_to_extent="1" force_rhr="0">
        <layer class="SimpleLine" enabled="1" pass="0" locked="0">
          <Option type="Map">
            <Option name="line_color" value="{not_recorded}" type="QString"/>
            <Option name="line_width" value="3.6" type="QString"/>
            <Option name="line_width_unit" value="RenderMetersInMapUnits" type="QString"/>
            <Option name="width_map_unit_scale" value="3x:0,0,1,0.28,1,1.20" type="QString"/>
            <Option name="line_style" value="solid" type="QString"/>
            <Option name="capstyle" value="flat" type="QString"/>
            <Option name="joinstyle" value="round" type="QString"/>
            <Option name="use_custom_dash" value="1" type="QString"/>
            <Option name="customdash" value="0.8;0.8" type="QString"/>
            <Option name="customdash_unit" value="MM" type="QString"/>
          </Option>
        </layer>
      </symbol>
    </symbols>
  </renderer-v2>
</qgis>
