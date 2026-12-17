module YuandianBadelineHelperSampleTrigger

using ..Ahorn, Maple

@mapdef Trigger "YuandianBadelineHelper/SampleTrigger" SampleTrigger(
    x::Integer, y::Integer, width::Integer=Maple.defaultTriggerWidth, height::Integer=Maple.defaultTriggerHeight,
    sampleProperty::Integer=0
)

const placements = Ahorn.PlacementDict(
    "Sample Trigger (YuandianBadelineHelper)" => Ahorn.EntityPlacement(
        SampleTrigger,
        "rectangle",
    )
)

end