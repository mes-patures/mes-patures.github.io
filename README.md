# Les sons de Pâtures

Fichier de reconnaissance des sons d'animaux de l'application Pâtures.

`patures-sons-1.tflite`
- taille : 44 352 064 octets
- SHA-256 : `9055cc88c5f08253750a776fb83a2b79567dfa782abca852f5a0938fca9933c9`

L'application le télécharge quand la personne le demande, et contrôle sa taille et son empreinte avant de s'en servir. Il ne changera pas sous ce nom : un autre fichier porterait un autre numéro.

**D'où il vient.** Il est tiré de BirdNET+ V3.0 (Global 10K), Copyright (c) 2026 The BirdNET Team, publié dans https://github.com/birdnet-team/birdnet-live-app sous licence Apache 2.0. Le texte de la licence est joint (`LICENSE.txt`) ; les règles d'usage de l'équipe : https://github.com/birdnet-team/model-converter/blob/main/ACCEPTABLE_USE.md

**Ce qui a changé.** Seuls restent les animaux sauvages de France métropolitaine, les animaux de la ferme, la voix humaine et des bruits courants (719 classes sur 10 239) ; le modèle est rendu plus prudent pour les classes souvent reconnues à tort, comme dans l'application de l'équipe ; le fichier est au format TensorFlow Lite, pour des sons de trois secondes. Ses poids restent sur 16 bits, comme ceux de l'original.

Pâtures n'est ni une application de l'équipe BirdNET, ni approuvée par elle.
