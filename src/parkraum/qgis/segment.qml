<!DOCTYPE qgis PUBLIC 'http://mrcc.com/qgis.dtd' 'SYSTEM'>
<qgis version="3.28" styleCategories="Symbology|Rendering" hasScaleBasedVisibilityFlag="0" minScale="100000000" maxScale="0">
  <renderer-v2 type="categorizedSymbol" attr="if(&quot;is_remnant&quot;, 'remnant', &quot;parking_rule&quot;)" symbollevels="0" enableorderby="0" forceraster="0">
    <categories>
      <category value="free" label="kostenlos" symbol="0" render="true" type="string"/>
      <category value="paid" label="mit Parkschein" symbol="1" render="true" type="string"/>
      <category value="mixed" label="Parkschein oder Bewohnerausweis" symbol="2" render="true" type="string"/>
      <category value="residents" label="nur Bewohner" symbol="3" render="true" type="string"/>
      <category value="reserved" label="reserviert oder Halteverbot" symbol="4" render="true" type="string"/>
      <category value="unknown" label="Regelung nicht bekannt" symbol="5" render="true" type="string"/>
      <category value="remnant" label="Reststück ohne Stellplatz" symbol="6" render="false" type="string"/>
    </categories>
    <symbols>
        <symbol name="0" type="line" alpha="1" clip_to_extent="1" force_rhr="0">
          <layer class="SimpleLine" enabled="1" pass="0" locked="0">
            <Option type="Map">
              <Option name="line_color" value="{dark}" type="QString"/>
              <Option name="line_width" value="3" type="QString"/>
              <Option name="line_width_unit" value="RenderMetersInMapUnits" type="QString"/>
              <Option name="width_map_unit_scale" value="3x:0,0,1,0.5,0,0" type="QString"/>
              <Option name="line_style" value="solid" type="QString"/>
              <Option name="capstyle" value="flat" type="QString"/>
              <Option name="joinstyle" value="round" type="QString"/>
            </Option>
          </layer>
          <layer class="SimpleLine" enabled="1" pass="0" locked="0">
            <Option type="Map">
              <Option name="line_color" value="{green}" type="QString"/>
              <Option name="line_width" value="2" type="QString"/>
              <Option name="line_width_unit" value="RenderMetersInMapUnits" type="QString"/>
              <Option name="width_map_unit_scale" value="3x:0,0,1,0.45,0,0" type="QString"/>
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
              <Option name="line_width" value="3" type="QString"/>
              <Option name="line_width_unit" value="RenderMetersInMapUnits" type="QString"/>
              <Option name="width_map_unit_scale" value="3x:0,0,1,0.5,0,0" type="QString"/>
              <Option name="line_style" value="solid" type="QString"/>
              <Option name="capstyle" value="flat" type="QString"/>
              <Option name="joinstyle" value="round" type="QString"/>
            </Option>
          </layer>
          <layer class="SimpleLine" enabled="1" pass="0" locked="0">
            <Option type="Map">
              <Option name="line_color" value="{red}" type="QString"/>
              <Option name="line_width" value="2" type="QString"/>
              <Option name="line_width_unit" value="RenderMetersInMapUnits" type="QString"/>
              <Option name="width_map_unit_scale" value="3x:0,0,1,0.45,0,0" type="QString"/>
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
              <Option name="line_width" value="3" type="QString"/>
              <Option name="line_width_unit" value="RenderMetersInMapUnits" type="QString"/>
              <Option name="width_map_unit_scale" value="3x:0,0,1,0.5,0,0" type="QString"/>
              <Option name="line_style" value="solid" type="QString"/>
              <Option name="capstyle" value="flat" type="QString"/>
              <Option name="joinstyle" value="round" type="QString"/>
            </Option>
          </layer>
          <layer class="SimpleLine" enabled="1" pass="0" locked="0">
            <Option type="Map">
              <Option name="line_color" value="{yellow}" type="QString"/>
              <Option name="line_width" value="2" type="QString"/>
              <Option name="line_width_unit" value="RenderMetersInMapUnits" type="QString"/>
              <Option name="width_map_unit_scale" value="3x:0,0,1,0.45,0,0" type="QString"/>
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
              <Option name="line_width" value="3" type="QString"/>
              <Option name="line_width_unit" value="RenderMetersInMapUnits" type="QString"/>
              <Option name="width_map_unit_scale" value="3x:0,0,1,0.5,0,0" type="QString"/>
              <Option name="line_style" value="solid" type="QString"/>
              <Option name="capstyle" value="flat" type="QString"/>
              <Option name="joinstyle" value="round" type="QString"/>
            </Option>
          </layer>
          <layer class="SimpleLine" enabled="1" pass="0" locked="0">
            <Option type="Map">
              <Option name="line_color" value="{purple}" type="QString"/>
              <Option name="line_width" value="2" type="QString"/>
              <Option name="line_width_unit" value="RenderMetersInMapUnits" type="QString"/>
              <Option name="width_map_unit_scale" value="3x:0,0,1,0.45,0,0" type="QString"/>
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
              <Option name="line_width" value="3" type="QString"/>
              <Option name="line_width_unit" value="RenderMetersInMapUnits" type="QString"/>
              <Option name="width_map_unit_scale" value="3x:0,0,1,0.5,0,0" type="QString"/>
              <Option name="line_style" value="solid" type="QString"/>
              <Option name="capstyle" value="flat" type="QString"/>
              <Option name="joinstyle" value="round" type="QString"/>
            </Option>
          </layer>
          <layer class="SimpleLine" enabled="1" pass="0" locked="0">
            <Option type="Map">
              <Option name="line_color" value="{blue}" type="QString"/>
              <Option name="line_width" value="2" type="QString"/>
              <Option name="line_width_unit" value="RenderMetersInMapUnits" type="QString"/>
              <Option name="width_map_unit_scale" value="3x:0,0,1,0.45,0,0" type="QString"/>
              <Option name="line_style" value="solid" type="QString"/>
              <Option name="capstyle" value="flat" type="QString"/>
              <Option name="joinstyle" value="round" type="QString"/>
            </Option>
          </layer>
        </symbol>
        <symbol name="5" type="line" alpha="1" clip_to_extent="1" force_rhr="0">
          <layer class="SimpleLine" enabled="1" pass="0" locked="0">
            <Option type="Map">
              <Option name="line_color" value="{dark}" type="QString"/>
              <Option name="line_width" value="3" type="QString"/>
              <Option name="line_width_unit" value="RenderMetersInMapUnits" type="QString"/>
              <Option name="width_map_unit_scale" value="3x:0,0,1,0.5,0,0" type="QString"/>
              <Option name="line_style" value="solid" type="QString"/>
              <Option name="capstyle" value="flat" type="QString"/>
              <Option name="joinstyle" value="round" type="QString"/>
            </Option>
          </layer>
          <layer class="SimpleLine" enabled="1" pass="0" locked="0">
            <Option type="Map">
              <Option name="line_color" value="{dark}" type="QString"/>
              <Option name="line_width" value="2" type="QString"/>
              <Option name="line_width_unit" value="RenderMetersInMapUnits" type="QString"/>
              <Option name="width_map_unit_scale" value="3x:0,0,1,0.45,0,0" type="QString"/>
              <Option name="line_style" value="solid" type="QString"/>
              <Option name="capstyle" value="flat" type="QString"/>
              <Option name="joinstyle" value="round" type="QString"/>
            </Option>
          </layer>
          <layer class="SimpleLine" enabled="1" pass="0" locked="0">
            <Option type="Map">
              <Option name="line_color" value="{white}" type="QString"/>
              <Option name="line_width" value="0.7" type="QString"/>
              <Option name="line_width_unit" value="RenderMetersInMapUnits" type="QString"/>
              <Option name="width_map_unit_scale" value="3x:0,0,1,0.15,0,0" type="QString"/>
              <Option name="line_style" value="dash" type="QString"/>
              <Option name="capstyle" value="flat" type="QString"/>
              <Option name="joinstyle" value="round" type="QString"/>
            </Option>
          </layer>
        </symbol>
        <symbol name="6" type="line" alpha="1" clip_to_extent="1" force_rhr="0">
          <layer class="SimpleLine" enabled="1" pass="0" locked="0">
            <Option type="Map">
              <Option name="line_color" value="{none}" type="QString"/>
              <Option name="line_width" value="1" type="QString"/>
              <Option name="line_width_unit" value="RenderMetersInMapUnits" type="QString"/>
              <Option name="width_map_unit_scale" value="3x:0,0,1,0.2,0,0" type="QString"/>
              <Option name="line_style" value="solid" type="QString"/>
              <Option name="capstyle" value="flat" type="QString"/>
              <Option name="joinstyle" value="round" type="QString"/>
            </Option>
          </layer>
        </symbol>
    </symbols>
  </renderer-v2>
</qgis>
