import React from 'react';
import { Composition } from 'remotion';
import { Trailer } from './Trailer';

export const RemotionRoot = () => {
  return (
    <>
      <Composition
        id="SafeCapTrailer"
        component={Trailer}
        durationInFrames={2250} // 75 seconds @ 30fps
        fps={30}
        width={1920}
        height={1080}
      />
    </>
  );
};
