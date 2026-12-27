<!DOCTYPE qgis PUBLIC 'http://mrcc.com/qgis.dtd' 'SYSTEM'>
<qgis version="3.28" styleCategories="Symbology|Rendering" hasScaleBasedVisibilityFlag="0" minScale="100000000" maxScale="0">
  <renderer-v2 type="RuleRenderer" symbollevels="0" enableorderby="0" forceraster="0">
    <rules key="root">
      <rule key="area" symbol="0" label="Fläche" filter="geometry_type($geometry) = 'Polygon'"/>
      <rule key="point" symbol="1" label="Punkt" filter="geometry_type($geometry) = 'Point'"/>
    </rules>
    <symbols>
        <symbol name="0" type="fill" alpha="1" clip_to_extent="1" force_rhr="0">
          <layer class="SimpleFill" enabled="1" pass="0" locked="0">
            <Option type="Map">
              <Option name="color" value="{parking_area:0.7}" type="QString"/>
              <Option name="style" value="solid" type="QString"/>
              <Option name="outline_color" value="{parking_area_border}" type="QString"/>
              <Option name="outline_style" value="solid" type="QString"/>
              <Option name="outline_width" value="0.26" type="QString"/>
              <Option name="outline_width_unit" value="MM" type="QString"/>
            </Option>
          </layer>
        </symbol>
        <symbol name="1" type="marker" alpha="1" clip_to_extent="1" force_rhr="0">
          <layer class="SimpleMarker" enabled="1" pass="0" locked="0">
            <Option type="Map">
              <Option name="name" value="circle" type="QString"/>
              <Option name="color" value="{parking_area}" type="QString"/>
              <Option name="outline_color" value="{parking_area_border}" type="QString"/>
              <Option name="outline_style" value="solid" type="QString"/>
              <Option name="outline_width" value="0.26" type="QString"/>
              <Option name="outline_width_unit" value="MM" type="QString"/>
              <Option name="size" value="2.6" type="QString"/>
              <Option name="size_unit" value="MM" type="QString"/>
            </Option>
          </layer>
        </symbol>
    </symbols>
  </renderer-v2>
</qgis>
