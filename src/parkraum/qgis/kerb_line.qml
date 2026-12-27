<!DOCTYPE qgis PUBLIC 'http://mrcc.com/qgis.dtd' 'SYSTEM'>
<qgis version="3.28" styleCategories="Symbology|Rendering" hasScaleBasedVisibilityFlag="0" minScale="100000000" maxScale="0">
  <renderer-v2 type="categorizedSymbol" attr="status" symbollevels="0" enableorderby="0" forceraster="0">
    <categories>
      <category value="parking" label="Parken" symbol="0" render="true" type="string"/>
      <category value="separate" label="separat erfasste Parkfläche" symbol="1" render="true" type="string"/>
      <category value="no_parking" label="kein Parken" symbol="2" render="true" type="string"/>
      <category value="unknown" label="ohne Angaben in OSM" symbol="3" render="true" type="string"/>
      <category value="not_expected" label="keine Angaben zu erwarten" symbol="4" render="true" type="string"/>
    </categories>
    <symbols>
        <symbol name="0" type="line" alpha="1" clip_to_extent="1" force_rhr="0">
          <layer class="SimpleLine" enabled="1" pass="0" locked="0">
            <Option type="Map">
              <Option name="line_color" value="{none}" type="QString"/>
              <Option name="line_width" value="1" type="QString"/>
              <Option name="line_width_unit" value="RenderMetersInMapUnits" type="QString"/>
              <Option name="width_map_unit_scale" value="3x:0,0,1,0.3,0,0" type="QString"/>
              <Option name="line_style" value="solid" type="QString"/>
              <Option name="capstyle" value="flat" type="QString"/>
              <Option name="joinstyle" value="round" type="QString"/>
            </Option>
          </layer>
        </symbol>
        <symbol name="1" type="line" alpha="1" clip_to_extent="1" force_rhr="0">
          <layer class="SimpleLine" enabled="1" pass="0" locked="0">
            <Option type="Map">
              <Option name="line_color" value="{parking_area}" type="QString"/>
              <Option name="line_width" value="1" type="QString"/>
              <Option name="line_width_unit" value="RenderMetersInMapUnits" type="QString"/>
              <Option name="width_map_unit_scale" value="3x:0,0,1,0.3,0,0" type="QString"/>
              <Option name="line_style" value="solid" type="QString"/>
              <Option name="capstyle" value="flat" type="QString"/>
              <Option name="joinstyle" value="round" type="QString"/>
            </Option>
          </layer>
        </symbol>
        <symbol name="2" type="line" alpha="1" clip_to_extent="1" force_rhr="0">
          <layer class="SimpleLine" enabled="1" pass="0" locked="0">
            <Option type="Map">
              <Option name="line_color" value="{no_parking}" type="QString"/>
              <Option name="line_width" value="1" type="QString"/>
              <Option name="line_width_unit" value="RenderMetersInMapUnits" type="QString"/>
              <Option name="width_map_unit_scale" value="3x:0,0,1,0.25,0,0" type="QString"/>
              <Option name="line_style" value="solid" type="QString"/>
              <Option name="capstyle" value="flat" type="QString"/>
              <Option name="joinstyle" value="round" type="QString"/>
            </Option>
          </layer>
        </symbol>
        <symbol name="3" type="line" alpha="1" clip_to_extent="1" force_rhr="0">
          <layer class="SimpleLine" enabled="1" pass="0" locked="0">
            <Option type="Map">
              <Option name="line_color" value="{not_recorded}" type="QString"/>
              <Option name="line_width" value="1.2" type="QString"/>
              <Option name="line_width_unit" value="RenderMetersInMapUnits" type="QString"/>
              <Option name="width_map_unit_scale" value="3x:0,0,1,0.4,0,0" type="QString"/>
              <Option name="line_style" value="dash" type="QString"/>
              <Option name="capstyle" value="flat" type="QString"/>
              <Option name="joinstyle" value="round" type="QString"/>
            </Option>
          </layer>
        </symbol>
        <symbol name="4" type="line" alpha="1" clip_to_extent="1" force_rhr="0">
          <layer class="SimpleLine" enabled="1" pass="0" locked="0">
            <Option type="Map">
              <Option name="line_color" value="{none}" type="QString"/>
              <Option name="line_width" value="1" type="QString"/>
              <Option name="line_width_unit" value="RenderMetersInMapUnits" type="QString"/>
              <Option name="width_map_unit_scale" value="3x:0,0,1,0.2,0,0" type="QString"/>
              <Option name="line_style" value="dot" type="QString"/>
              <Option name="capstyle" value="flat" type="QString"/>
              <Option name="joinstyle" value="round" type="QString"/>
            </Option>
          </layer>
        </symbol>
    </symbols>
  </renderer-v2>
</qgis>
