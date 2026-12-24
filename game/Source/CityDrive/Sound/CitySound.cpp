#include "Sound/CitySound.h"

#include "HAL/IConsoleManager.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"

namespace
{
	TAutoConsoleVariable<float> Volume(TEXT("City.Volume"), 0.5f, TEXT("Loudness of the whole game, 0 to 1. 0.5 is 12 dB below full"));
	TAutoConsoleVariable<float> Honking(TEXT("City.Honking"), 0.5f, TEXT("Loudness of all horns, 0 to 1. 0 turns them off, everything else stays"));

	uint32 Word(const TArray<uint8>& B, int32 At) { return static_cast<uint32>(B[At]) | static_cast<uint32>(B[At + 1]) << 8 | static_cast<uint32>(B[At + 2]) << 16 | static_cast<uint32>(B[At + 3]) << 24; }

	// Only what make/synth.cpp writes: 44 bytes of header, 16 bit, 48 kHz.
	bool ReadWav(const FString& File, int32 Channels, std::vector<int16_t>& Out)
	{
		TArray<uint8> B;
		if (!FFileHelper::LoadFileToArray(B, *File) || B.Num() < 60 || Word(B, 0) != 0x46464952 || Word(B, 24) != 48000 || B[22] != Channels || B[34] != 16) return false;
		const int32 Count = FMath::Min(static_cast<int32>(Word(B, 40)), B.Num() - 44) / 2;
		Out.resize(static_cast<size_t>(Count));
		FMemory::Memcpy(Out.data(), B.GetData() + 44, static_cast<SIZE_T>(Count) * 2);
		return true;
	}
}

UCitySound::UCitySound(const FObjectInitializer& ObjectInit) : Super(ObjectInit)
{
	NumChannels = 2;
	bAllowSpatialization = false;  // left and right are worked out by the mixer
}

bool UCitySound::Begin()
{
	const FString Folder = FPaths::ProjectContentDir() / TEXT("Data/Sound");
	for (int32 I = 0; I < citysound::kSounds; ++I)
	{
		const citysound::Id Id = static_cast<citysound::Id>(I);
		std::vector<int16_t> Samples;
		const FString File = Folder / FString(UTF8_TO_TCHAR(citysound::info(Id).name)) + TEXT(".wav");
		if (!ReadWav(File, citysound::info(Id).channels, Samples))
		{
			UE_LOG(LogTemp, Warning, TEXT("City sound: %s is missing or damaged, so there is no sound"), *File);
			return false;
		}
		Mixer.setSound(Id, std::move(Samples), citysound::info(Id).channels);
	}
	bReady = true;
	Start();
	return true;
}

void UCitySound::ReadSliders()
{
	Director.master = FMath::Clamp(Volume.GetValueOnGameThread(), 0.f, 1.f);
	Director.horns = FMath::Clamp(Honking.GetValueOnGameThread(), 0.f, 1.f);
}

void UCitySound::Follow(const citydrive::Sim& Sim, const citysound::Around& Around, float DeltaSeconds)
{
	if (!bReady) return;
	ReadSliders();
	Listener.update(Sim, Around, DeltaSeconds, Director, Mixer);
}

void UCitySound::Quiet()
{
	if (bReady) Mixer.show({}, 0.f, 0.f);
}

bool UCitySound::Init(int32& SampleRate)
{
	SampleRate = citysound::kRate;
	return true;
}

int32 UCitySound::OnGenerateAudio(float* OutAudio, int32 NumSamples)
{
	Mixer.render(OutAudio, NumSamples / 2);
	return NumSamples;
}
