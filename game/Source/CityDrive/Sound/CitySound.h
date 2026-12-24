// The sound of the drive in Unreal: one synth component that plays what CitySoundCore mixes. Needs the module AudioMixer.
#pragma once

#include "CoreMinimal.h"
#include "Components/SynthComponent.h"
#include "Sound/CitySoundBridge.h"
#include "CitySound.generated.h"

UCLASS()
class CITYDRIVE_API UCitySound : public USynthComponent
{
	GENERATED_BODY()

public:
	UCitySound(const FObjectInitializer& Init);

	/** Reads the WAV files in Content/Data/Sound and starts, silent at first. False if one is missing: then the game stays silent. */
	bool Begin();
	/** Once a frame, after the drive has moved on. */
	void Follow(const citydrive::Sim& Sim, const citysound::Around& Around, float DeltaSeconds);
	/** Nothing to hear: no drive, or the debrief. */
	void Quiet();

protected:
	virtual bool Init(int32& SampleRate) override;
	virtual int32 OnGenerateAudio(float* OutAudio, int32 NumSamples) override;

private:
	void ReadSliders();
	citysound::Mixer Mixer;
	citysound::Director Director;
	citysound::DriveListener Listener;
	bool bReady = false;
};
